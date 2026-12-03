"""Attach nearby place labels to highest ranked Hyderabad cells.

Uses public OpenStreetMap/Photon *reverse geocoding*, conservatively (<=12
queries per run, >=1.15s apart), and caches the responses. The results are
approximate names, NOT verified administrative polygon intersections.
A lack of internet leaves readable coordinate-based names, never grid IDs.

Run: python -m geospatial.places
"""
from __future__ import annotations
import json, time, re
from pathlib import Path
import requests
from backend.scoring import analyze

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data'/'real_sites.geojson'
CACHE=ROOT/'data'/'area_name_cache.json'
REVERSE='https://photon.komoot.io/reverse'


def readable_name(lon,lat):
    return f'Area near {float(lat):.3f}°N, {float(lon):.3f}°E'


def pick_osm_name(response):
    """Prefer settlement/suburb names, not a random store next to cell centre."""
    acceptable={'city','suburb','district','locality','village','town','hamlet','neighbourhood'}
    for item in response.get('features',[]):
        p=item.get('properties') or {}
        for field in ('name','locality','district','city'):
            name=str(p.get(field) or '').strip()
            if not name:continue
            if field!='name' or (p.get('osm_key')=='place' and p.get('osm_value') in acceptable):
                if name.casefold() not in {'hyderabad','telangana','india'} and not re.fullmatch(r'\d+',name) and len(name)>2:
                    return name
        # Broader fallback: city or district context, not a shop/POI name.
        for field in ('city','district','county'):
            if p.get(field) and str(p[field]).casefold() not in {'hyderabad','telangana','india'}:return str(p[field])
    return None


def enrich(path=SOURCE,max_online=12,query_online=True):
    path=Path(path)
    if not path.exists():
        print('No map file yet. Run data.bat first.')
        return 0
    fc=json.loads(path.read_text(encoding='utf-8'))
    scored=analyze(fc)
    ordered=[p['id'] for p in scored['summary']['top_candidates']]
    # Use reverse lookups for top recommendations first.
    feat_by_id={f['properties']['id']:f for f in fc.get('features',[])}
    original_names={k:v['properties'].get('name') for k,v in feat_by_id.items()}
    cached={}
    if CACHE.exists():
        try: cached=json.loads(CACHE.read_text(encoding='utf-8'))
        except (OSError,ValueError): pass
    # Keep every feature's descriptive fallback even without web access.
    for f in fc.get('features',[]):
        p=f['properties'];cen=p.get('centroid')
        if not cen:continue
        old=p.get('name') or ''
        if not old or old.startswith('Hyderabad area') or old==p['id']:
            p['name']=readable_name(*cen)
        elif old.startswith('Near ') and old!='':
            pass
        elif old.startswith('Area near '):
            pass
    successes=0;failures=0
    for id_ in ordered[:max_online]:
        f=feat_by_id.get(id_)
        if not f:continue
        p=f['properties'];lon,lat=p['centroid']
        key=f'{lat:.5f},{lon:.5f}'
        if key in cached:
            place=cached[key]
        elif query_online:
            try:
                r=requests.get(REVERSE,params={'lat':lat,'lon':lon,'limit':4,'radius':5,'lang':'en'},
                    headers={'User-Agent':'RechargeSense-RenewCrew-student-project/0.5 (educational prototype)'},
                    timeout=(5,8))
                r.raise_for_status()
                place=pick_osm_name(r.json())
                cached[key]=place
                time.sleep(1.15)
            except (requests.RequestException,ValueError) as e:
                failures+=1
                print('Place lookup not available:',str(e)[:100],flush=True)
                if failures>=2:
                    print('Skipping remaining online labels; coordinate names remain available.')
                    break
                continue
        else: continue
        if place and place.casefold() not in ('hyderabad','telangana','india'):
            p['name']='Near '+place
            p['place_name_source']='OpenStreetMap / Photon reverse lookup (approximate)'
            successes+=1
    if successes or any(original_names.get(f['properties']['id'])!=f['properties'].get('name') for f in fc['features']):
        path.write_text(json.dumps(fc,ensure_ascii=False,indent=2),encoding='utf-8')
    CACHE.write_text(json.dumps(cached,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Area labels ready. Named from OSM: {successes}. Remaining areas show map coordinates.')
    return successes

if __name__=='__main__': enrich()
