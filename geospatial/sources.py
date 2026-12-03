"""Download *real* source rasters (no Earth Engine) for a small Hyderabad pilot.

Run: python geospatial/sources.py
Source-specific errors are reported; missing sources are NOT replaced with fake values.
Internet connectivity is required. Reads only a small bounding box when COG/WCS supports it.
"""
from __future__ import annotations
import argparse, json, os, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlencode

import requests
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_geom
from rasterio.io import MemoryFile
from shapely.geometry import box, mapping
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw'
RAW.mkdir(parents=True, exist_ok=True)
# Initial AOI, NOT a delineated watershed (lon_min, lat_min, lon_max, lat_max)
AOI = (78.31, 17.27, 78.65, 17.57)
PC = 'https://planetarycomputer.microsoft.com/api/stac/v1/search'
CHIRPS_BASE = 'https://data.chc.ucsb.edu/products/CHIRPS/v3.0/annual/global/tifs'
HEADERS = {'User-Agent':'RechargeSense-educational-research/0.2'}


def geom_for_dataset(ds, bbox=AOI):
    shape = mapping(box(*bbox))
    return transform_geom('EPSG:4326', ds.crs, shape) if ds.crs else shape


def crop_to_file(src, output:Path, bbox=AOI):
    with rasterio.open(src) as ds:
        if ds.crs is None: raise ValueError('Raster has no defined CRS')
        arr, trans = mask(ds, [geom_for_dataset(ds,bbox)], crop=True, filled=True)
        if arr.size==0: raise ValueError('No raster cells inside study area')
        profile = ds.profile.copy()
        profile.update(driver='GTiff',height=arr.shape[1],width=arr.shape[2],transform=trans,
                       compress='deflate', tiled=False)
        with rasterio.open(output,'w',**profile) as dst: dst.write(arr)
    with rasterio.open(output) as check:
        if check.count<1 or check.width<1: raise ValueError('Invalid exported GeoTIFF')
    print('  Saved',output.name,'(',round(output.stat().st_size/1024),'KiB )')


def pc_collection(collection, asset, dest, year=None):
    import planetary_computer
    params={'collections':collection,'bbox':','.join(map(str,AOI)),'limit':100}
    if year:params['datetime']=f'{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z'
    r=requests.get(PC,params=params,headers=HEADERS,timeout=60);r.raise_for_status()
    js=r.json()
    if 'features' not in js:raise ValueError('Planetary Computer STAC search did not return features')
    items=[f for f in js['features'] if asset in f.get('assets',{})]
    if collection=='esa-worldcover':
        items=[f for f in items if str(f.get('properties',{}).get('datetime','')).startswith('2021') or
               '2021' in f.get('id','') or str(f.get('properties',{}).get('esa_worldcover:product_version'))=='2.0.0']
    if not items:raise ValueError(f'No matching {collection} {asset} tile for AOI')
    # Pilot AOI should normally intersect a single tile; multiple tiles are explicitly flagged.
    if len(items)>1:
        ids=[f.get('id') for f in items]
        print('  WARNING: multiple items intersect area:',ids,'; selecting first. Check coverage carefully.')
    tile=items[0]
    url=planetary_computer.sign(tile['assets'][asset]['href'])
    print('  STAC item:',tile['id'])
    crop_to_file(url,dest)
    return {'source':collection,'item_id':tile['id'],'asset':asset,'spatial_resolution': '10 m' if asset=='map' else '~30 m',
            'period':'2021' if collection=='esa-worldcover' else 'SRTM acquisition era',
            'stac_search':r.url}


def download_chirps(year, output):
    url=f'{CHIRPS_BASE}/chirps-v3.0.{year}.tif'
    print('  Reading rainfall:',url)
    # Try HTTP-range reading (works for servers supporting GDAL remote range requests).
    # Fall back to a full TIFF download if the remote GeoTIFF cannot be opened directly.
    try:
        crop_to_file(url,output)
    except Exception as first:
        print('  Remote ranged read failed, downloading source raster:',str(first)[:180])
        with tempfile.TemporaryDirectory() as tmp:
            full=Path(tmp)/f'chirps_{year}.tif'
            with requests.get(url,headers=HEADERS,stream=True,timeout=180) as resp:
                resp.raise_for_status()
                with open(full,'wb') as f:
                    for block in resp.iter_content(chunk_size=1024*1024):
                        if block:f.write(block)
            crop_to_file(full,output)
    return {'source':'CHIRPS v3 final annual','year':year,'url':url,'native_resolution':'0.05 degrees',
            'measurement':'annual rainfall total in mm; NOT recharge volume'}


def soilgrids_coverage(prop, dest):
    """Download a Hyderabad surface-soil subset from the official SoilGrids WCS.

    SoilGrids calls its Interrupted Goode Homolosine grid EPSG:152160, but this
    surrogate identifier is not in most local PROJ registries. Use the actual
    Goode Homolosine projection for local coordinate transforms, and the
    published surrogate EPSG identifier only in the WCS request.
    """
    from pyproj import CRS
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject, Resampling
    igh=CRS.from_proj4('+proj=igh +lon_0=0 +datum=WGS84 +units=m +no_defs +type=crs')
    t=Transformer.from_crs('EPSG:4326',igh,always_xy=True)
    # Include extra points along boundaries to account for the curvilinear grid.
    samples=[]
    for i in range(9):
        x=AOI[0]+(AOI[2]-AOI[0])*i/8
        samples.extend([(x,AOI[1]),(x,AOI[3])])
        y=AOI[1]+(AOI[3]-AOI[1])*i/8
        samples.extend([(AOI[0],y),(AOI[2],y)])
    coords=[t.transform(lon,lat) for lon,lat in samples]
    xs=[v[0] for v in coords];ys=[v[1] for v in coords]
    xmin,xmax=min(xs)-500,max(xs)+500
    ymin,ymax=min(ys)-500,max(ys)+500
    params={
      'map':f'/map/{prop}.map','SERVICE':'WCS','VERSION':'1.0.0',
      'REQUEST':'GetCoverage','COVERAGE':f'{prop}_0-5cm_mean',
      'FORMAT':'GEOTIFF_INT16','CRS':'urn:ogc:def:crs:EPSG::152160',
      'BBOX':f'{xmin:.0f},{ymin:.0f},{xmax:.0f},{ymax:.0f}',
      'RESX':250,'RESY':250,
    }
    resp=requests.get('https://maps.isric.org/mapserv',params=params,timeout=(10,90),headers=HEADERS)
    resp.raise_for_status()
    if not resp.content.startswith((b'II*\x00',b'MM\x00*',b'II+\x00',b'MM\x00+')):
        raise ValueError('SoilGrids did not return a GeoTIFF: '+resp.text[:200])
    with MemoryFile(resp.content) as memory:
        with memory.open() as src:
            # Preserve native measured values while writing a small EPSG:4326 subset.
            res=0.0025
            width=max(1,round((AOI[2]-AOI[0])/res))
            height=max(1,round((AOI[3]-AOI[1])/res))
            dest_transform=from_bounds(*AOI,width,height)
            values=np.full((height,width),-9999.,dtype='float32')
            src_nodata=src.nodata if src.nodata is not None else -32768
            reproject(source=src.read(1),destination=values,
                src_transform=src.transform,src_crs=igh,src_nodata=src_nodata,
                dst_transform=dest_transform,dst_crs='EPSG:4326',dst_nodata=-9999.,
                resampling=Resampling.nearest)
            if not np.any(values!=-9999):
                raise ValueError('SoilGrids returned no usable soil pixels for Hyderabad')
            with rasterio.open(dest,'w',driver='GTiff',height=height,width=width,
                count=1,dtype='float32',crs='EPSG:4326',transform=dest_transform,
                nodata=-9999.,compress='deflate') as dst:dst.write(values,1)
    print('  Saved',dest.name)
    return {'source':'ISRIC SoilGrids WCS 250m','property':prop,'depth':'0–5cm',
            'units':'native SoilGrids stored units; divide by 100 for percent texture',
            'url':resp.url}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--sources',nargs='+',choices=['landcover','elevation','rainfall','soil'],default=['landcover','elevation','rainfall','soil'])
    parser.add_argument('--years',nargs='+',type=int,default=[2023,2024,2025],help='CHIRPS full calendar years (default 2023–2025)')
    args=parser.parse_args()
    manifest={'study_area_bbox_wgs84':list(AOI),'boundary_type':'RECTANGULAR PILOT ONLY; NOT A VERIFIED WATERSHED',
              'downloaded_files':{},'errors':{},'method':'Public datasets; no Google Earth Engine',
              'recharge_validated':False}
    # Reuse completed datasets: no need to download large satellite tiles again.
    previous_path=RAW/'download_manifest.json'
    if previous_path.exists():
        try:
            previous=json.loads(previous_path.read_text(encoding='utf-8'))
            if previous.get('study_area_bbox_wgs84')==list(AOI):
                manifest['downloaded_files'].update(previous.get('downloaded_files',{}))
        except (ValueError,OSError):pass
    jobs=[]
    if 'landcover' in args.sources:
        jobs.append(('landcover',RAW/'landcover_esa_worldcover_2021.tif',lambda p:pc_collection('esa-worldcover','map',p,year=2021)))
    if 'elevation' in args.sources:
        jobs.append(('elevation',RAW/'elevation_nasadem.tif',lambda p:pc_collection('nasadem','elevation',p)))
    if 'rainfall' in args.sources:
        for year in args.years:jobs.append((f'rainfall_{year}',RAW/f'rainfall_chirps_{year}.tif',lambda p,year=year:download_chirps(year,p)))
    if 'soil' in args.sources:
        for prop in ['sand','clay']:
            jobs.append((f'soil_{prop}',RAW/f'soilgrids_{prop}_0-5cm.tif',lambda p,prop=prop:soilgrids_coverage(prop,p)))
    for name,path,work in jobs:
        if path.exists() and path.stat().st_size>512:
            try:
                with rasterio.open(path) as old:
                    if old.width>0 and old.height>0 and old.crs:
                        print('Already available:',name, '— skipping download')
                        manifest['downloaded_files'][name]={'path':str(path.relative_to(ROOT)).replace('\\','/'), 'status':'reused'}
                        (RAW/'download_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
                        continue
            except Exception:pass
        print('\nDownloading:',name)
        try:
            info=work(path)
            with rasterio.open(path) as ds:
                # Source might be empty even with raster pixels; process script also masks NoData.
                info.update(path=str(path.relative_to(ROOT)).replace('\\','/'),crs=str(ds.crs),width=ds.width,height=ds.height)
            manifest['downloaded_files'][name]=info
        except Exception as err:
            manifest['errors'][name]=str(err)
            if path.exists():path.unlink()
            print('  UNAVAILABLE:',err)
        (RAW/'download_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    successes=len(manifest['downloaded_files']);fails=len(manifest['errors'])
    print(f'\nAvailable {successes} data layers; {fails} failed. See data/raw/download_manifest.json')
    if fails:print('Download missing inputs manually if needed; do not substitute invented values.')
    return 0 if successes else 2

if __name__=='__main__':sys.exit(main())
