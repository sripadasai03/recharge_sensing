"""Retrieve official TGRAC groundwater-potential polygons for the Hyderabad pilot.

Source: Telangana Remote Sensing Applications Centre (TGRAC), Groundwater_Potential
ArcGIS REST layer 12. The 'LG_1' field describes rock type and 'LG_4' reports
recharge conditions. Rock name alone is NOT converted to a recharge score.

Usage: python -m geospatial.rock
Offline option: copy a GeoJSON to data/raw/rock_map.geojson. Each feature should
have properties rock_type and optionally recharge_conditions (or TGRAC LG_1/LG_4).
"""
from __future__ import annotations
import json
from pathlib import Path
import requests
from shapely.geometry import Polygon, mapping, shape
from shapely.ops import unary_union
from .sources import AOI, RAW
from .maps import save_manifest

URL = 'https://tgrac.telangana.gov.in/arcgis/rest/services/GWDPotential_Folder/Groundwater_Potential/MapServer/12/query'
OUT = RAW / 'rock_map.geojson'
FIELDS = ['FID', 'LG_1', 'LG_4', 'LG_5B', 'LG_12A']


def esri_polygon(rings):
    """Convert ArcGIS polygon rings (clockwise shells) into GeoJSON geometry."""
    shells, holes = [], []
    for pts in rings or []:
        xy = [(p[0], p[1]) for p in pts if len(p) >= 2]
        if len(xy) < 4:
            continue
        polygon = Polygon(xy)
        if polygon.is_empty or polygon.area <= 0:
            continue
        # Esri JSON uses clockwise outer rings, counterclockwise holes.
        if polygon.exterior.is_ccw:
            holes.append(xy)
        else:
            shells.append(xy)
    if not shells:  # Fallback if an upstream service uses reversed ring orientation.
        if not holes:
            return None
        biggest=max(holes,key=lambda x: Polygon(x).area)
        shells=[biggest]
        holes=[h for h in holes if h is not biggest]
    polys = []
    for shell in shells:
        base = Polygon(shell)
        inside = [h for h in holes if base.contains(Polygon(h).representative_point())]
        p = Polygon(shell, holes=inside)
        if not p.is_valid:
            p = p.buffer(0)
        if not p.is_empty:
            polys.append(p)
    return unary_union(polys) if polys else None


def convert_features(records):
    features = []
    for record in records:
        a = record.get('attributes', {})
        geom = record.get('geometry', {})
        try:
            poly = esri_polygon(geom.get('rings', []))
        except Exception:
            continue
        if poly is None or poly.is_empty:
            continue
        props = {
            'rock_type': a.get('LG_1'),
            'recharge_conditions': a.get('LG_4'),
            'aquifer_material': a.get('LG_5B'),
            'recharge_structures': a.get('LG_12A'),
            'source_id': a.get('FID'),
            'source': 'TGRAC Ground Water Potential, layer 12',
        }
        features.append({'type':'Feature','geometry':mapping(poly),'properties':props})
    return features


def fetch():
    if OUT.exists():
        fc=json.loads(OUT.read_text(encoding='utf-8'))
        if fc.get('type')=='FeatureCollection' and fc.get('features'):
            print('Rock map already available:',len(fc['features']),'features')
            return True
    xmin,ymin,xmax,ymax=AOI
    params = {'f':'json','where':'1=1','geometry':f'{xmin},{ymin},{xmax},{ymax}',
              'geometryType':'esriGeometryEnvelope','spatialRel':'esriSpatialRelIntersects',
              'inSR':4326,'outSR':4326,'returnIdsOnly':'true'}
    session = requests.Session()
    try:
        print('Fetching rock and recharge-condition map from TGRAC...',flush=True)
        r=session.get(URL,params=params,timeout=(10,40));r.raise_for_status(); payload=r.json()
        if 'error' in payload:raise RuntimeError(str(payload['error']))
        ids=payload.get('objectIds')
        records=[]
        if ids is not None:
            if len(ids)>5000:raise RuntimeError('Unexpected number of polygons. Stopping to avoid large downloads.')
            for start in range(0,len(ids),100):
                page=session.get(URL,params={'f':'json','objectIds':','.join(map(str,ids[start:start+100])),
                  'outFields':','.join(FIELDS),'returnGeometry':'true','outSR':4326},timeout=(10,45))
                page.raise_for_status(); obj=page.json()
                if 'error' in obj:raise RuntimeError(str(obj['error']))
                records.extend(obj.get('features',[]))
        else:
            direct=session.get(URL,params={**params,'returnIdsOnly':'false',
              'outFields':','.join(FIELDS),'returnGeometry':'true'},timeout=(10,45))
            direct.raise_for_status(); obj=direct.json()
            if 'error' in obj:raise RuntimeError(str(obj['error']))
            if obj.get('exceededTransferLimit'):raise RuntimeError('Query returned an incomplete page; try a smaller study area.')
            records=obj.get('features',[])
        features=convert_features(records)
        if not features:
            raise RuntimeError('No usable geological polygons returned for the Hyderabad area.')
        fc={'type':'FeatureCollection','metadata':{'source':URL.rsplit('/query',1)[0],
              'rock_field':'LG_1','recharge_field':'LG_4',
              'note':'Published geological information, not a locally validated recharge rating'},
              'features':features}
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(json.dumps(fc),encoding='utf-8')
        save_manifest('geology',{'path':'data/raw/rock_map.geojson',
            'source':'TGRAC groundwater-potential polygon map, layer 12',
            'features':len(features)})
        print('Saved',len(features),'geological polygons to',OUT)
        return True
    except (requests.RequestException,ValueError,RuntimeError) as exc:
        save_manifest('geology',{},error=str(exc))
        print('Rock map not available:',exc)
        print('You can manually save a geological GeoJSON as data/raw/rock_map.geojson.')
        return False


def score_recharge_condition(text):
    """Only map explicitly graded *recharge conditions*, not a bare rock name.

    This transparent scale is a prototype assumption, subject to geological review.
    Ambiguous combined categories remain unscored.
    """
    if not isinstance(text,str) or not text.strip():return None
    import re
    t = re.sub(r'\s+',' ',text.strip().casefold())
    # Accept only a standalone classification or a short clearly marked rating.
    t=re.sub(r'^(recharge conditions?|recharge potential)\s*[:=-]\s*','',t)
    ratings={'very good':.90,'excellent':.90,'high':.85,'good':.75,
             'moderate':.50,'medium':.50,'fair':.50,'poor':.25,'low':.25,'very poor':.10}
    return ratings.get(t)


def load_polygons():
    if not OUT.exists():return []
    try:
        fc=json.loads(OUT.read_text(encoding='utf-8'))
        values=[]
        for item in fc.get('features',[]):
            geom=shape(item['geometry'])
            if geom.is_empty:continue
            values.append((geom,item.get('properties',{})))
        return values
    except (OSError,ValueError,KeyError):return []


def lookup(polygon, polygons):
    """Use polygon containing cell centre; do not infer across missing coverage."""
    if not polygons:return None
    centre=polygon.representative_point()
    for geom,p in polygons:
        if geom.covers(centre):
            rock=p.get('rock_type') or p.get('LG_1')
            condition=p.get('recharge_conditions') or p.get('LG_4')
            return {'rock_type':rock,'recharge_conditions':condition,
                'aquifer_material':p.get('aquifer_material') or p.get('LG_5B'),
                'geology_factor_rating':score_recharge_condition(condition),
                'source':'TGRAC groundwater potential (location overlay)'}
    return None

if __name__=='__main__':
    raise SystemExit(0 if fetch() else 1)
