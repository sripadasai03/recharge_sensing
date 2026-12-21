"""User-uploaded, geolocated monitoring well and Telangana-wide IMD observation endpoints.

Real monitoring observations are NEVER used as recharge suitability scores.
Location search is offline, uses the imported well inventory rather than a web geocoder.
"""
from __future__ import annotations
import math,re,sqlite3, threading, time, requests, json
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data'/'observations.sqlite'
router=APIRouter(prefix='/api',tags=['Observed groundwater and rainfall'])
PHOTON_CACHE={}
PHOTON_LOCK=threading.Lock()
PHOTON_LAST=[0.]
# Pilot data covers this rectangle. A station from the imported CSV must not
# masquerade as a mapped neighbourhood if its recorded coordinates fall outside.
PILOT_BBOX=(78.31,17.27,78.65,17.57)  # xmin, ymin, xmax, ymax

def inside_pilot(lat,lon):
    xmin,ymin,xmax,ymax=PILOT_BBOX
    return xmin<=lon<=xmax and ymin<=lat<=ymax

# Audited OpenStreetMap place fallback for the reported Shaikpet error. This is
# a *locality* point, NEVER a substituted monitoring-well coordinate. Keep the
# list conservative rather than inventing locations for ambiguous names.
# OSM node 2935018020 (place=suburb), 17.4058 N, 78.40065 E.
def mapped_locality(name, node, lat, lon):
    return {'id':f'osm-node-{node}', 'kind':'verified-locality',
      'well_id':None,'name':name,'label':f'{name}, Hyderabad, Telangana (OpenStreetMap locality)',
      'lat':lat,'lon':lon,'source':f'https://www.openstreetmap.org/node/{node}'}

# Coordinates checked against OpenStreetMap locality nodes. These are
# representative location points, not precise neighborhood boundaries.
KNOWN_HYDERABAD_PLACES={
    'shaikpet': mapped_locality('Shaikpet',2935018020,17.4058,78.40065),
    'gachibowli': mapped_locality('Gachibowli',701232038,17.44362,78.35196),
    'golconda': mapped_locality('Golconda',245640504,17.3873,78.4057),
    'miyapur': mapped_locality('Miyapur',4711167390,17.49816,78.35676),
    'jubilee hills': mapped_locality('Jubilee Hills',2926946740,17.43084,78.41029),
    'khairatabad': {'id':'locality-khairatabad','kind':'approximate-locality',
        'well_id':None,'name':'Khairatabad','label':'Khairatabad, Hyderabad (approximate locality centre)',
        'lat':17.4289,'lon':78.4594},
}
LOCAL_ALIASES={'sheikpet':'shaikpet','sheikhpet':'shaikpet','shaik pet':'shaikpet',
               'gachi bowli':'gachibowli','gol konda':'golconda',
               'golkonda':'golconda','jubileehills':'jubilee hills',
               'khairat bad':'khairatabad','khairtabad':'khairatabad'}

def photon_search(term,limit=4):
    # A limited, on-submit lookup against the public Photon demonstration geocoder.
    # Not a guaranteed production SLA; use responsibly and cache searches.
    cachekey=term.casefold().strip()
    with PHOTON_LOCK:
        cached=PHOTON_CACHE.get(cachekey)
        if cached and time.monotonic()-cached[0]<3600:return cached[1]
        if time.monotonic()-PHOTON_LAST[0]<1.05:return []
        PHOTON_LAST[0]=time.monotonic()
    try:
        response=requests.get('https://photon.komoot.io/api',params={
          'q':term,'limit':min(limit,5),'bbox':'78.15,17.1,78.8,17.75'},
          headers={'User-Agent':'RechargeSense-RenewCrew-academic-prototype/0.4 (+https://github.com/komoot/photon)'},timeout=5)
        response.raise_for_status()
        out=[]
        for item in response.json().get('features',[]):
            co=item.get('geometry',{}).get('coordinates')
            prop=item.get('properties',{})
            if not co or len(co)<2:continue
            lon,lat=co[:2]
            if not (17.1<=lat<=17.75 and 78.15<=lon<=78.8):continue
            label=', '.join(dict.fromkeys(str(prop.get(k)) for k in ('name','city','district') if prop.get(k)))
            out.append({'id':'photon-'+str(prop.get('osm_id',len(out))),
                'kind':'online-osm-place','well_id':None,'name':prop.get('name') or label,
                'label':label,'lat':lat,'lon':lon})
        with PHOTON_LOCK:PHOTON_CACHE[cachekey]=(time.monotonic(),out)
        return out
    except (requests.RequestException,ValueError):return []

# Public OSM geocoding is a best-effort fallback; never autocomplete remotely.
# Nominatim limits use to one request per second and requires a named User-Agent.
NOMINATIM_CACHE={}
NOMINATIM_LOCK=threading.Lock()
NOMINATIM_LAST=[0.]

def nominatim_search(term,limit=4):
    key=term.strip().casefold()
    with NOMINATIM_LOCK:
        cached=NOMINATIM_CACHE.get(key)
        if cached and time.monotonic()-cached[0]<3600:
            return cached[1]
        if time.monotonic()-NOMINATIM_LAST[0]<1.1:
            return []
        NOMINATIM_LAST[0]=time.monotonic()
    try:
        resp=requests.get('https://nominatim.openstreetmap.org/search',params={
            'q':f'{term}, Hyderabad, Telangana, India',
            'format':'jsonv2','addressdetails':1,'limit':min(limit,5),
            'viewbox':'78.31,17.57,78.65,17.27','bounded':1},
            headers={'User-Agent':'ReChargeSense-RenewCrew-academic-project/1.0 (https://github.com/sripadasai03/recharge_sensing)',
                     'Accept-Language':'en'},timeout=6)
        resp.raise_for_status()
        out=[]
        for i,item in enumerate(resp.json()):
            lat=float(item['lat']);lon=float(item['lon'])
            if not inside_pilot(lat,lon):continue
            address=item.get('address',{})
            short=(address.get('suburb') or address.get('neighbourhood') or
                   address.get('village') or address.get('town') or item.get('name') or term)
            display=item.get('display_name') or f'{short}, Hyderabad'
            out.append({'id':f'osm-{item.get("osm_type", "place")}-{item.get("osm_id",i)}',
                'kind':'online-osm-place','well_id':None,'name':str(short),
                'label':str(display)[:175], 'lat':lat,'lon':lon})
        with NOMINATIM_LOCK:NOMINATIM_CACHE[key]=(time.monotonic(),out)
        return out
    except (requests.RequestException,ValueError,KeyError,TypeError):return []

def grid_label_search(term,limit=4):
    """Every processed cell is searchable by ID and named grid reference offline."""
    file=ROOT/'data'/'real_sites.geojson'
    if not file.exists():return []
    try:
        cells=json.loads(file.read_text(encoding='utf-8')).get('features',[])
    except (OSError,ValueError):return []
    phrase=term.casefold().strip()
    matches=[]
    for feature in cells:
        prop=feature.get('properties',{})
        name=str(prop.get('name') or '')
        cell_id=str(prop.get('id') or '')
        # Avoid flooding an ordinary place search with every generic "Area near" label.
        if not (phrase in cell_id.casefold() or (len(phrase)>3 and phrase in name.casefold() and not phrase.startswith('area'))):continue
        centre=prop.get('centroid')
        if not centre or len(centre)<2:continue
        matches.append({'id':f'grid-{cell_id}','kind':'grid-cell','well_id':None,
           'name':name or cell_id,'label':f'{name or cell_id} (grid {cell_id})',
           'lat':float(centre[1]),'lon':float(centre[0])})
        if len(matches)>=limit:break
    return matches

# Offline suggestions are instant and do not make external geocoder requests.
@router.get('/places/suggestions')
def place_suggestions(q:str=Query(min_length=1,max_length=100),limit:int=Query(4,ge=1,le=6)):
    term=' '.join(q.casefold().strip().split())
    items=[]
    for name,place in KNOWN_HYDERABAD_PLACES.items():
        if name.startswith(term) or term in name:
            items.append(place)
    if len(items)<limit:items+=grid_label_search(q,limit-len(items))
    return {'results':items[:limit], 'source':'offline localities and grid-cell references'}

def connection():
    if not DB.exists():raise HTTPException(status_code=503,detail='Observed CSV database not yet imported.')
    db=sqlite3.connect(DB)
    db.row_factory=sqlite3.Row
    return db

def rowdict(v):return dict(v) if v is not None else None

def haversine(lat1,lon1,lat2,lon2):
    p1,p2=math.radians(lat1),math.radians(lat2)
    a=math.sin((p2-p1)/2)**2+math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 6371*2*math.atan2(math.sqrt(a),math.sqrt(1-a))

@router.get('/places/search')
def search_places(q:str=Query(min_length=2,max_length=100),limit:int=Query(4,ge=1,le=6),online:bool=False):
    """Search mapped Hyderabad localities, or offline station inventory when online=False."""
    term=q.strip()
    coords=re.fullmatch(r'\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*',term)
    if coords:
        lat,lon=map(float,coords.groups())
        if not -90<=lat<=90 or not -180<=lon<=180:raise HTTPException(400,'Invalid coordinates')
        return {'scope':'Coordinate search only (not geocoding)','results':[{'id':'coordinates','kind':'coordinates','name':f'{lat:.5f}, {lon:.5f}','lat':lat,'lon':lon,'well_id':None}], 'note':'Suitability only exists within processed pilot grid coverage.'}
    # Always support direct scoring-cell lookup, even without online geocoding.
    grid_hits=grid_label_search(term,limit)
    if grid_hits and (term.casefold().startswith('hyd-') or term.casefold().startswith('near ') or term.casefold().startswith('area ')):
        return {'scope':'Hyderabad scored grid','results':grid_hits,
                'note':'Scores are assigned to whole grid cells, not to individual buildings.'}
    db=connection()
    try:
        pattern='%'+term.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        hits=db.execute('''SELECT well_id,name,village,block,district,lat,lon,last_date,latest_level_mbgl
          FROM wells WHERE name LIKE ? ESCAPE '\\' COLLATE NOCASE
          OR village LIKE ? ESCAPE '\\' COLLATE NOCASE
          OR block LIKE ? ESCAPE '\\' COLLATE NOCASE
          OR district LIKE ? ESCAPE '\\' COLLATE NOCASE
          ORDER BY CASE WHEN lower(name)=lower(?) THEN 0 WHEN lower(name) LIKE lower(?) THEN 1 ELSE 2 END,
                   last_date DESC, name LIMIT ?''',(pattern,pattern,pattern,pattern,term,term+'%',max(12,limit*3))).fetchall()
        result=[]
        for w in hits:
            wd=dict(w)
            # The imported statewide well file contains serious coordinate
            # inconsistencies (e.g. Shaikpet 17.5919, 79.2738). For a
            # Hyderabad pilot *place* search, omit out-of-pilot stations.
            # This does not alter or discard historical observations.
            if not inside_pilot(wd['lat'],wd['lon']):
                continue
            result.append({'id':f'well-{wd["well_id"]}','kind':'well', 'well_id':wd['well_id'],
             'name':wd['name'],'label':f'{wd["name"]} · {wd["district"]} (monitoring well)',
             'lat':wd['lat'],'lon':wd['lon'],'last_date':wd['last_date']})
            if len(result)>=limit:break
        normalized=' '.join(term.casefold().split())
        normalized=re.sub(r'(?:,?\s*(?:hyderabad|telangana|india))+$','',normalized).strip(' ,')
        normalized=LOCAL_ALIASES.get(normalized,normalized)
        stable=[KNOWN_HYDERABAD_PLACES[normalized]] if normalized in KNOWN_HYDERABAD_PLACES else []
        extra=photon_search(term,limit=4) if online and len(term)>=3 and not stable else []
        # A photon result outside the actual scoring coverage cannot give a grid
        # score. Try a bounded second geocoder before declaring 'No match'.
        if online and not stable and not any(inside_pilot(p['lat'],p['lon']) for p in extra):
            extra=nominatim_search(term,limit=limit)
        elif online and not stable and not any((p.get('name') or '').casefold()==normalized for p in extra):
            extra=nominatim_search(term,limit=limit)+extra
        extra=[p for p in extra if inside_pilot(p['lat'],p['lon'])]
        # Prefer known, independently mapped localities; then live OSM
        # geocoding, then in-coverage monitoring wells.
        extra.sort(key=lambda item:(not inside_pilot(item['lat'],item['lon']),
                                    (item.get('name') or '').casefold()!=normalized))
        # Keep only a few distinct places. Photon may return multiple OSM objects
        # representing exactly the same suburb, and well inventory names can overlap.
        # Prioritize proper place matches over monitoring-station names.
        results=[]
        used_names=set()
        # The frontend's online search must not fall back to unreliable
        # well coordinates when OSM geocoding is down or rate-limited.
        for item in stable+extra+([] if online else result):
            name=(item.get('name') or '').strip().casefold()
            # Drop substring-only well matches, e.g. KALWAL for query ALWAL.
            if item.get('kind')=='well' and not (name==term.casefold() or name.startswith(term.casefold())):
                continue
            # A named well is useful only if it adds something beyond the place result.
            key=' '.join(name.split())
            if key in used_names:continue
            used_names.add(key)
            results.append(item)
            if len(results)>=limit:break
        return {'scope':'Hyderabad pilot: OpenStreetMap place names and nearby monitoring-well inventory',
                'results':results,
                'note':'Public OSM geocoding is best-effort. Use latitude, longitude or click inside a scoring cell when a place name cannot be resolved. Monitoring-well coordinates are not substitutes for locality points.'}
    finally:db.close()

@router.get('/groundwater/nearby')
def nearby(lat:float=Query(ge=-90,le=90),lon:float=Query(ge=-180,le=180),
           radius_km:float=Query(25,gt=0,le=100),limit:int=Query(5,ge=1,le=30)):
    db=connection()
    try:
        # Bounding box decreases the Python distance calculation workload.
        delta_lat=radius_km/110.6
        delta_lon=radius_km/(111.3*max(.15,math.cos(math.radians(lat))))
        wells=db.execute('''SELECT * FROM wells WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?''',
                         (lat-delta_lat,lat+delta_lat,lon-delta_lon,lon+delta_lon)).fetchall()
        ordered=[]
        for w in wells:
            w=dict(w); dist=haversine(lat,lon,w['lat'],w['lon'])
            # For a Hyderabad-pilot query, stations labelled as distant
            # Telangana districts may have incorrectly imported coordinates
            # near Hyderabad. Do not present them as nearby Hyderabad wells.
            if inside_pilot(lat,lon) and str(w.get('district') or '').upper() not in {'HYDERABAD','RANGAREDDY','MEDCHAL'}:
                continue
            if dist<=radius_km:
                w['distance_km']=round(dist,2)
                w['coordinate_verified']=False
                # Imported well coordinates have not been independently checked.
                # Zero depth can be a placeholder; preserve it but flag review.
                w['metadata_review_flag']=not inside_pilot(w['lat'],w['lon'])
                w['zero_depth_needs_review']=(w.get('latest_level_mbgl') is not None and float(w['latest_level_mbgl'])==0.0)
                ordered.append(w)
        ordered.sort(key=lambda w:w['distance_km'])
        return {'location':{'lat':lat,'lon':lon},'radius_km':radius_km,'wells':ordered[:limit],
                'available_count':len(ordered),
                'interpretation':'Nearest observed monitoring wells (point readings), not recharge site scores. Do not spatially interpolate these levels.'}
    finally:db.close()

@router.get('/groundwater/wells/{well_id}/history')
def well_history(well_id:int,limit:int=Query(72,ge=1,le=300)):
    db=connection()
    try:
        well=db.execute('SELECT * FROM wells WHERE well_id=?',(well_id,)).fetchone()
        if well is None:raise HTTPException(404,'Well not found')
        readings=db.execute('''SELECT date,round(level_mbgl,3) AS level_mbgl
           FROM well_levels WHERE well_id=? ORDER BY date DESC LIMIT ?''',(well_id,limit)).fetchall()
        return {'well':rowdict(well),'readings':list(reversed([rowdict(v) for v in readings])),
                'unit':'metres below ground level (mbgl)',
                'interpretation':'Smaller mbgl generally means a shallower measured groundwater depth. Seasonal change, borehole design and site context matter.'}
    finally:db.close()

@router.get('/rainfall/telangana')
def telangana_rainfall(limit:int=Query(30,ge=1,le=180)):
    db=connection()
    try:
        rows=db.execute('''SELECT * FROM rainfall WHERE state='TELANGANA' ORDER BY date DESC LIMIT ?''',(limit,)).fetchall()
        count=db.execute('SELECT count(*) FROM rainfall WHERE state=\'TELANGANA\'').fetchone()[0]
        return {'region':'TELANGANA', 'scale':'STATE-WIDE IMD aggregation; NOT localized rainfall for any searched well or pilot cell',
                'days_available':count,'records':list(reversed([rowdict(v) for v in rows])),
                'note':'IMD source rows cover only their recorded dates; do not use as CHIRPS spatial pixels or groundwater recharge volume.'}
    finally:db.close()

@router.get('/observations/summary')
def observation_summary():
    db=connection()
    try:
        w=db.execute('SELECT count(*),sum(records),min(first_date),max(last_date) FROM wells').fetchone()
        r=db.execute('SELECT count(*),min(date),max(date) FROM rainfall').fetchone()
        return {'well_count':w[0],'groundwater_observation_count':w[1],
             'well_coverage_start':w[2],'well_coverage_end':w[3],
             'telangana_rainfall_daily_records':r[0],'rainfall_start':r[1],'rainfall_end':r[2],
             'sources':['User-uploaded Telangana SGWD manual groundwater level CSV','User-uploaded IMD statewise daily rainfall CSV'],
             'caveat':'No geology layer, aquifer recharge potential, or site-level rainfall derived from these two CSVs.'}
    finally:db.close()
