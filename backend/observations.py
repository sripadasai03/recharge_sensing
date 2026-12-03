"""User-uploaded, geolocated monitoring well and Telangana-wide IMD observation endpoints.

Real monitoring observations are NEVER used as recharge suitability scores.
Location search is offline, uses the imported well inventory rather than a web geocoder.
"""
from __future__ import annotations
import math,re,sqlite3, threading, time, requests
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data'/'observations.sqlite'
router=APIRouter(prefix='/api',tags=['Observed groundwater and rainfall'])
PHOTON_CACHE={}
PHOTON_LOCK=threading.Lock()
PHOTON_LAST=[0.]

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
    """Search coordinates or names from Telangana's observed well inventory. Not generic geocoding."""
    term=q.strip()
    coords=re.fullmatch(r'\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*',term)
    if coords:
        lat,lon=map(float,coords.groups())
        if not -90<=lat<=90 or not -180<=lon<=180:raise HTTPException(400,'Invalid coordinates')
        return {'scope':'Coordinate search only (not geocoding)','results':[{'id':'coordinates','kind':'coordinates','name':f'{lat:.5f}, {lon:.5f}','lat':lat,'lon':lon,'well_id':None}], 'note':'Suitability only exists within processed pilot grid coverage.'}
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
        districts={}
        for w in hits:
            wd=dict(w)
            result.append({'id':f'well-{wd["well_id"]}','kind':'well', 'well_id':wd['well_id'],
             'name':wd['name'],'label':f'{wd["name"]} · {wd["district"]} (monitoring well)',
             'lat':wd['lat'],'lon':wd['lon'],'last_date':wd['last_date']})
            if len(result)>=limit:break
        # District result means the centroid of monitoring well locations, NOT the actual district centroid.
        # This is used only if no named monitoring locations were found.
        if not result:
            d=db.execute('''SELECT district,AVG(lat) AS lat,AVG(lon) AS lon,COUNT(*) AS n
                FROM wells WHERE district LIKE ? ESCAPE '\\' COLLATE NOCASE
                GROUP BY district ORDER BY n DESC LIMIT ?''',(pattern,limit)).fetchall()
            for a in d:result.append({'id':f'district-{a["district"]}','kind':'well-network-center',
              'well_id':None,'name':a['district'],'label':f'{a["district"]} district · monitoring-network center',
              'lat':a['lat'],'lon':a['lon']})
        extra=photon_search(term,limit=4) if online and len(term)>=3 else []
        # Keep only a few distinct places. Photon may return multiple OSM objects
        # representing exactly the same suburb, and well inventory names can overlap.
        # Prioritize proper place matches over monitoring-station names.
        results=[]
        used_names=set()
        for item in extra+result:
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
        return {'scope':'Public Photon/OpenStreetMap place names (when available) + uploaded Telangana well station names and coordinates',
                'results':results,'note':'Online geocoding is on-submit and may fail or be rate-limited; offline well search still works. Suitability is available only wherever real environmental rasters have been processed.'}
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
            if dist<=radius_km:
                w['distance_km']=round(dist,2)
                w['coordinate_verified']=False
                w['metadata_review_flag']=(15.8<lat<20 and 77<lon<82 and 17.337<=w['lat']<=17.402 and 78.425<=w['lon']<=78.533 and w['district'] not in ['HYDERABAD','RANGAREDDY','MEDCHAL'])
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
