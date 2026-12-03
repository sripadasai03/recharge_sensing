"""Turn downloaded *observed* rasters into site attributes for the existing UI.

No numerical input is invented. Missing geology and road-access factor
ratings remain null. The output is an UNVALIDATED ENVIRONMENTAL SCREENING INDEX,
not an aquifer model, approved recharge site map or machine-learning prediction.

Run: python geospatial/scores.py
"""
from __future__ import annotations
import json, math, statistics
from collections import Counter
from pathlib import Path
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import reproject,Resampling,calculate_default_transform
from shapely.geometry import box, mapping, shape

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data'/'raw'
PROCESSED=ROOT/'data'/'processed'
PROCESSED.mkdir(parents=True,exist_ok=True)
OUT=ROOT/'data'/'real_sites.geojson'
from .sources import AOI
from . import rock
GEOM=ROOT/'data'/'hyderabad_study_grid.geojson'

def make_grid():
    # Approx. 3–4 km cell widths; rainfall remains coarser than this grid.
    xmin,ymin,xmax,ymax=AOI
    step=.035
    features=[]
    row=0
    y=ymin
    while y<ymax-1e-7:
        col=0;x=xmin
        while x<xmax-1e-7:
            poly=box(x,y,min(x+step,xmax),min(y+step,ymax))
            cen=poly.centroid
            features.append({'type':'Feature','geometry':mapping(poly),
              'properties':{'id':f'HYD-{row+1:02d}{col+1:02d}',
                            'name':f'Area near {cen.y:.3f}°N, {cen.x:.3f}°E',
                            'centroid':[round(cen.x,6),round(cen.y,6)]}})
            x+=step;col+=1
        y+=step;row+=1
    fc={'type':'FeatureCollection','metadata':{'study_area_bbox':list(AOI),'region':'Hyderabad study area'},'features':features}
    GEOM.write_text(json.dumps(fc),encoding='utf-8')
    return features


LANDCOVER_RATING={10:.5,20:.55,30:.65,40:.6,50:0.,60:.5,70:0.,80:0.,90:0.,95:0.,100:.25}
LANDCOVER_NAME={10:'Tree cover',20:'Shrubland',30:'Grassland',40:'Cropland',50:'Built-up',60:'Bare/sparse',70:'Snow/ice',80:'Permanent water',90:'Wetland',95:'Mangrove',100:'Moss/lichen'}


def read_values(path, polygon, band=1):
    """Read valid raster values within WGS84 polygon; no interpolation to finer detail."""
    if not path.exists():return np.array([])
    with rasterio.open(path) as src:
        from rasterio.warp import transform_geom
        ge=transform_geom('EPSG:4326',src.crs,mapping(polygon))
        try:
            a,_=mask(src,[ge],crop=True,indexes=band,filled=False,all_touched=True)
        except ValueError:return np.array([])
        v=a.compressed() if hasattr(a,'compressed') else a.ravel()
        v=np.asarray(v,dtype=float)
        return v[np.isfinite(v)]


def med(path, polygon):
    a=read_values(path,polygon)
    return float(np.median(a)) if a.size else None


def derive_slope(elev_path, out_path):
    """Slope degrees in UTM Zone 44N, approximately 30 m grid; mask DEM voids."""
    with rasterio.open(elev_path) as ds:
        tr,w,h=calculate_default_transform(ds.crs,'EPSG:32644',ds.width,ds.height,*ds.bounds,resolution=30)
        out=np.full((h,w),np.nan,dtype='float32')
        reproject(source=rasterio.band(ds,1),destination=out,src_transform=ds.transform,
                  src_crs=ds.crs,src_nodata=ds.nodata,dst_transform=tr,
                  dst_crs='EPSG:32644',dst_nodata=np.nan,resampling=Resampling.bilinear)
        dx,dy=np.gradient(out,30.0,30.0)
        slope=np.degrees(np.arctan(np.sqrt(dx**2+dy**2)))
        slope[~np.isfinite(out)]=-9999
        with rasterio.open(out_path,'w',driver='GTiff',height=h,width=w,count=1,
             dtype='float32',crs='EPSG:32644',transform=tr,nodata=-9999,compress='deflate') as dst:
             dst.write(slope.astype('float32'),1)


def build():
    PROCESSED.mkdir(parents=True,exist_ok=True)
    regions=make_grid()
    manifest_file=RAW/'download_manifest.json'
    manifest=json.loads(manifest_file.read_text()) if manifest_file.exists() else {'downloaded_files':{},'errors':{}}
    paths={
        'landcover':RAW/'landcover_esa_worldcover_2021.tif',
        'elevation':(RAW/'elevation_srtm.tif' if (RAW/'elevation_srtm.tif').exists() else RAW/'elevation_nasadem.tif'),
        'soil_sand':RAW/'soilgrids_sand_0-5cm.tif',
        'soil_clay':RAW/'soilgrids_clay_0-5cm.tif',
    }
    rain=sorted(RAW.glob('rainfall_chirps_*.tif'))
    rainfall_source='CHIRPS v3'
    if not rain:
        rain=sorted(p for p in RAW.glob('rainfall_era5_*.tif') if not p.name.startswith('rainfall_era5_land_'))
        rainfall_source='Open-Meteo ERA5 reanalysis (~25 km), 2023–2025'
    if not rain:
        rain=sorted(RAW.glob('rainfall_era5_land_*.tif'))
        rainfall_source='Open-Meteo ERA5-Land (2023–2025)'
    if paths['elevation'].exists():
        slopepath=PROCESSED/'slope_nasadem_utm44.tif'
        derive_slope(paths['elevation'],slopepath)
        paths['slope']=slopepath
    present=[key for key,p in paths.items() if p.exists()]
    if not rain and not present:
        raise RuntimeError('No real rasters found. Run geospatial/sources.py first.')
    if not (paths['landcover'].exists() and 'slope' in paths):
        raise RuntimeError('Need actual WorldCover land cover and SRTM elevation/slope maps before generating any preliminary scores. Check data/raw/download_manifest.json.')

    geological_polygons = rock.load_polygons()
    features=[]
    for blank in regions:
        poly=shape(blank['geometry']); cen=poly.centroid
        geo = rock.lookup(poly, geological_polygons)
        rain_mm=[v for p in rain if (v:=med(p,poly)) is not None]
        annual_mm=round(float(np.mean(rain_mm)),2) if rain_mm else None
        slopedeg=med(paths['slope'],poly) if 'slope' in paths else None
        land_values=read_values(paths['landcover'],poly) if paths['landcover'].exists() else np.array([])
        land_class=int(Counter(map(int,land_values)).most_common(1)[0][0]) if land_values.size else None
        built_frac=float(np.mean(land_values==50)) if land_values.size else None
        water_frac=float(np.mean(np.isin(land_values,[80,90,95]))) if land_values.size else None
        sand=med(paths['soil_sand'],poly) if paths['soil_sand'].exists() else None
        clay=med(paths['soil_clay'],poly) if paths['soil_clay'].exists() else None
        # ISRIC raw map values are scaled; values /100 yield % by mass for sand/clay.
        sand_pct=sand/100 if sand is not None else None
        clay_pct=clay/100 if clay is not None else None
        if sand_pct is not None and not (0<=sand_pct<=100):sand_pct=None
        if clay_pct is not None and not (0<=clay_pct<=100):clay_pct=None
        # Transparently provisional scoring transforms; not calibrated hydrologically.
        factors={
            'rainfall':min(1.,max(0.,(annual_mm-300)/900)) if annual_mm is not None else None,
            'soil':min(1.,max(0.,(sand_pct-clay_pct+40)/120)) if sand_pct is not None and clay_pct is not None else None,
            'slope':max(0.,min(1.,1-slopedeg/15)) if slopedeg is not None else None,
            'landcover':LANDCOVER_RATING.get(land_class) if land_class is not None else None,
            'geology':geo['geology_factor_rating'] if geo else None, # Only an explicit recharge-condition grade; never inferred from bare rock type.
        }
        constraints=[]
        if built_frac is not None and built_frac>.5:constraints.append('Majority built-up (screening heuristic)')
        if water_frac is not None and water_frac>.5:constraints.append('Majority water/wetland (screening heuristic)')
        p={'id':blank['properties']['id'],'name':blank['properties']['name'],
           'centroid':[round(cen.x,6),round(cen.y,6)],'factors':factors,
           'road_access':None,'constraints':constraints,
           'observed':{'annual_rainfall_mean_mm':annual_mm,'rainfall_years':[int(x.stem.split('_')[-1]) for x in rain],
            'rainfall_source':rainfall_source if rain else 'Rainfall not downloaded',
            'slope_degrees':round(slopedeg,2) if slopedeg is not None else None,
            'landcover_worldcover_2021_class':land_class,
            'landcover_label':LANDCOVER_NAME.get(land_class),
            'builtup_fraction_in_cell':round(built_frac,3) if built_frac is not None else None,
            'soil_sand_pct_0_5cm':round(sand_pct,2) if sand_pct is not None else None,
            'soil_clay_pct_0_5cm':round(clay_pct,2) if clay_pct is not None else None,
            'rock_type':geo['rock_type'] if geo else None,
            'recharge_conditions':geo['recharge_conditions'] if geo else None,
            'aquifer_material':geo['aquifer_material'] if geo else None,
            'geology_source':geo['source'] if geo else None},
           'available_sources':[x for x,val in factors.items() if val is not None],
           'missing_sources':[x for x,val in factors.items() if val is None],
           'data_confidence':f'Initial estimate from {sum(v is not None for v in factors.values())} available environmental layers. Missing factors must be collected before final site decisions.'}
        features.append({'type':'Feature','geometry':blank['geometry'],'properties':p})
    active=sorted({factor for f in features for factor,v in f['properties']['factors'].items() if v is not None})
    out={'type':'FeatureCollection','metadata':{
        'dataset_status':'OBSERVED_INPUTS_UNVALIDATED_INDEX','real_inputs':True,
        'region_label':'Hyderabad study area (rectangular pilot)',
        'sources_used':active,'sources_missing':[k for k in ['rainfall','soil','slope','landcover','geology'] if k not in active],
        'warning':'Preliminary environmental screening only; rock-type names are not converted into recharge ratings. TGRAC recharge-condition grade (where explicit) is a provisional factor and needs local review.',
        'source_manifest_path':'data/raw/download_manifest.json',
        'rainfall_source':rainfall_source if rain else 'Rainfall not downloaded',
        'spatial_caution':'CHIRPS approx 5.5 km; SoilGrids 250 m; WorldCover 10 m; NASADEM approx 30 m; grid cells do not increase source accuracy.'},
        'features':features}
    OUT.write_text(json.dumps(out,indent=2),encoding='utf-8')
    print('Wrote',OUT,'with',len(features),'geographic cells. Available score factors:',', '.join(active))
    print('Rock layer:', 'available' if geological_polygons else 'not downloaded', '; scored geology cells:', sum(f['properties']['factors']['geology'] is not None for f in features))
    return out

if __name__=='__main__':build()
