"""Add soil and TGRAC rock/recharge information to existing scoring cells.

Preserves real data already generated on the user's laptop. Does not redownload
land-cover or elevation rasters. Missing factors remain null, never fabricated.
"""
from __future__ import annotations
import json,sys
from pathlib import Path
from shapely.geometry import shape
from . import rock, sources, scores

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data'/'real_sites.geojson'
RAW=ROOT/'data'/'raw'


def apply_new_layers(fc, geo_polygons=None, sand_path=None, clay_path=None):
    geo_polygons=rock.load_polygons() if geo_polygons is None else geo_polygons
    sand_path=sand_path or RAW/'soilgrids_sand_0-5cm.tif'
    clay_path=clay_path or RAW/'soilgrids_clay_0-5cm.tif'
    n_rock=n_soil=0
    for feature in fc.get('features',[]):
        p=feature.setdefault('properties',{})
        factors=p.setdefault('factors',{})
        polygon=shape(feature['geometry'])
        geo=rock.lookup(polygon,geo_polygons)
        if geo:
            p.setdefault('observed',{}).update({
              'rock_type':geo['rock_type'],
              'recharge_conditions':geo['recharge_conditions'],
              'aquifer_material':geo['aquifer_material'],
              'geology_source':geo['source'],
            })
            if geo['geology_factor_rating'] is not None:
                factors['geology']=geo['geology_factor_rating']
                n_rock+=1
        if sand_path.exists() and clay_path.exists():
            sand=scores.med(sand_path,polygon)
            clay=scores.med(clay_path,polygon)
            sand_pct=sand/100 if sand is not None else None
            clay_pct=clay/100 if clay is not None else None
            if (sand_pct is not None and clay_pct is not None and
                0<=sand_pct<=100 and 0<=clay_pct<=100):
                factors['soil']=min(1.,max(0.,(sand_pct-clay_pct+40)/120))
                p.setdefault('observed',{}).update({
                    'soil_sand_pct_0_5cm':round(sand_pct,2),
                    'soil_clay_pct_0_5cm':round(clay_pct,2),
                })
                n_soil+=1
        p['available_sources']=[k for k,v in factors.items() if v is not None]
        p['missing_sources']=[k for k in scores.FACTORS if factors.get(k) is None] if hasattr(scores,'FACTORS') else [k for k in ['rainfall','soil','slope','landcover','geology'] if factors.get(k) is None]
    m=fc.setdefault('metadata',{})
    m['sources_used']=sorted({k for f in fc['features'] for k,v in f['properties']['factors'].items() if v is not None})
    m['sources_missing']=[k for k in ['rainfall','soil','slope','landcover','geology'] if k not in m['sources_used']]
    m['geology_method']='Score rock/recharge factor only when TGRAC LG_4 explicitly reports a single good/moderate/poor grade. Otherwise show rock description without a rating.'
    return n_rock,n_soil


def main():
    if not OUT.exists():
        print('No saved scored map yet. Use data.bat to download land cover and terrain first.')
        return 1
    print('Updating existing Hyderabad scores without downloading the main map again...')
    soil_files=[RAW/'soilgrids_sand_0-5cm.tif',RAW/'soilgrids_clay_0-5cm.tif']
    if not all(p.exists() for p in soil_files):
        argv=sys.argv[:]
        try:
            sys.argv=['sources','--sources','soil']
            sources.main()
        except Exception as exc:
            print('Soil download unavailable:',str(exc)[:180])
        finally:sys.argv=argv
    try:
        rock.fetch()
    except Exception as exc:print('Rock data unavailable:',str(exc)[:180])
    fc=json.loads(OUT.read_text(encoding='utf-8'))
    rock_count,soil_count=apply_new_layers(fc)
    OUT.write_text(json.dumps(fc,indent=2),encoding='utf-8')
    print(f'Scored cells updated: rock/recharge-condition ratings in {rock_count}, soil in {soil_count} of {len(fc["features"])} cells.')
    if not rock_count:
        print('Rock is not counted in scores until TGRAC provides a usable recharge-condition grade for the location.')
    if not soil_count:
        print('Soil was not added; check data/raw/download_manifest.json or supply GeoTIFFs manually.')
    print('Restart the backend to load the updated files.')
    return 0
if __name__=='__main__':raise SystemExit(main())
