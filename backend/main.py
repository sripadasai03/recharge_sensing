"""RechargeSense API: Hyderabad maps and groundwater monitoring wells."""
from __future__ import annotations
import csv, io, json, os
from pathlib import Path
from typing import Dict,Optional
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from fastapi.responses import Response
from .pdf_report import build_pdf_report
from .scoring import FACTORS,DEFAULT_WEIGHTS,analyze
from .observations import router as observations_router

ROOT=Path(__file__).resolve().parents[1]
REAL=ROOT/'data'/'real_sites.geojson'
EMPTY=ROOT/'data'/'hyderabad_empty.geojson'
RAW_MANIFEST=ROOT/'data'/'raw'/'download_manifest.json'

def data_file():
    mode=os.environ.get('RECHARGESENSE_DATA_MODE','auto').lower()
    if mode=='real' and not REAL.exists():
        raise FileNotFoundError('Hyderabad maps are not processed yet. Run data.bat.')
    return REAL if REAL.exists() else EMPTY

app=FastAPI(title='RechargeSense API',version='0.5.0',
  description='Hyderabad groundwater planning and monitoring data.')
app.include_router(observations_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://recharge-sensing.onrender.com"
    ],
    allow_methods=["*"],
    allow_headers=["*"]
)


class Scenario(BaseModel):
    rainfall_change:float=Field(default=0,ge=-50,le=50)
    urbanization_change:float=Field(default=0,ge=0,le=100)
    weights:Optional[Dict[str,float]]=None


class PdfRequest(Scenario):
    selected_id:Optional[str]=None
    place_name:Optional[str]=Field(default=None,max_length=160)
    place_lat:Optional[float]=Field(default=None,ge=-90,le=90)
    place_lon:Optional[float]=Field(default=None,ge=-180,le=180)

def run(payload:Scenario):
    if payload.weights is not None:
        if any(k not in FACTORS for k in payload.weights):raise HTTPException(400,'Unknown factor')
        if any(v<0 or v>100 for v in payload.weights.values()):raise HTTPException(400,'Weights out of bounds')
        if sum({**DEFAULT_WEIGHTS,**payload.weights}.values())<=0:raise HTTPException(400,'At least one scoring weight must be positive')
    data=json.loads(data_file().read_text(encoding='utf-8'))
    return analyze(data,payload.rainfall_change,payload.urbanization_change,payload.weights)

@app.get('/api/health')
def health():
    file=data_file()
    try:
        fc=json.loads(file.read_text(encoding='utf-8'))
        feature_count=len(fc.get('features',[]))
    except (OSError,ValueError):
        feature_count=0
    return {'status':'ok','scored_area_count':feature_count,'data_mode':'HYDERABAD_SCREENING' if data_file()==REAL else 'MAP_DATA_PENDING',
            'observations_loaded':(ROOT/'data'/'observations.sqlite').exists(),
            'data_file':str(data_file().relative_to(ROOT))}

@app.get('/api/metadata')
def metadata():
    real=data_file()==REAL
    return {'project_title':'ReChargeSense – An Explainable GeoAI-Based Groundwater Recharge Planning and Decision Support System',
     'theme':'Geospatial Technology, Remote Sensing, and AI for Sustainable Water Resource Management',
     'data_mode':'HYDERABAD_SCREENING' if real else 'MAP_DATA_PENDING',
     'coverage_scope':'Hyderabad study area' if data_file()==REAL else 'Hyderabad maps not processed yet',
     'statewide_ready':False,
     'factors':FACTORS,'default_weights':DEFAULT_WEIGHTS,
     'observation_sources': ['User-uploaded Telangana monitoring well CSV (2007–May 2026)',
                             'User-uploaded statewise IMD daily rainfall CSV (Telangana rows Aug–Dec 2026)'],
     'geology_status':('TGRAC geology layer available; scores only use explicit recharge-condition grades.' if (ROOT/'data'/'raw'/'rock_map.geojson').exists() else 'Rock information not downloaded. The monitoring-well CSV is not a geological map.'),
     'verified_public_data_catalogs':[
      {'name':'ESA WorldCover (2021)','resolution':'10 m','url':'https://planetarycomputer.microsoft.com/dataset/esa-worldcover'},
      {'name':'NASADEM','resolution':'~30 m','url':'https://planetarycomputer.microsoft.com/dataset/nasadem'},
      {'name':'CHIRPS v3 rainfall','resolution':'0.05 degrees','url':'https://www.chc.ucsb.edu/data/chirps3'},
      {'name':'SoilGrids','resolution':'250 m','url':'https://docs.isric.org/globaldata/soilgrids/wcs.html'},
      {'name':'TGRAC groundwater reference','resolution':'varies','url':'https://tgrac.telangana.gov.in/GWD/GWP/Index.aspx'}],
     'limitation':'No fully validated recharge suitability model. Missing geology and verified site restrictions must not be invented.'}

@app.get('/api/coverage')
def coverage():
    manifest={}
    if RAW_MANIFEST.exists():
        try: manifest=json.loads(RAW_MANIFEST.read_text(encoding='utf-8'))
        except (ValueError,OSError):manifest={'error':'Invalid download manifest'}
    return {'scope':'hyderabad_study_area', 'ready':REAL.exists(),
            'available_layers':list(manifest.get('downloaded_files',{}).keys()),
            'download_errors':manifest.get('errors',{}),
            'study_area_bbox':[78.31,17.27,78.65,17.57]}

@app.post('/api/analyze')
def analyze_api(payload:Scenario):return run(payload)

@app.post('/api/report.csv')
def report_csv(payload:Scenario):
    data=run(payload);m=data['metadata'];out=io.StringIO();w=csv.writer(out)
    w.writerow([m['label']]);w.writerow(['Region',m['region']]);w.writerow(['Data mode',m['data_mode']])
    w.writerow(['Missing factors',','.join(m['missing_factors'])]);w.writerow(['Unvalidated','Not approved for engineering site selection'])
    w.writerow(['scenario_rainfall_change_pct',payload.rainfall_change,'scenario_urbanization_change_pct',payload.urbanization_change])
    w.writerow(['site_id','area_name','rank','baseline_rank','suitability_score','ranking_score','classification','constraints',
                'rainfall','soil','slope','landcover','geology','confidence'])
    for f in sorted(data['features'],key=lambda x:(x['properties']['rank'] is None,x['properties']['rank'] or 99999)):
        p=f['properties'];w.writerow([p['id'],p.get('name'),p['rank'],p['baseline_rank'],p['suitability_score'],p['ranking_score'],
        p['classification'],'; '.join(p['constraints']),*[p['normalized_factors'][k] for k in FACTORS],p['confidence_note']])
    return StreamingResponse(io.BytesIO(out.getvalue().encode('utf-8-sig')),media_type='text/csv',
        headers={'Content-Disposition':'attachment; filename="rechargesense_screening_report.csv"'})

@app.post('/api/report.pdf')
def report_pdf(payload:PdfRequest):
    result=run(payload)
    baseline=run(Scenario())
    if payload.selected_id and not any(f['properties']['id']==payload.selected_id for f in result['features']):
        raise HTTPException(400,'Unknown scoring cell')
    pdf=build_pdf_report(result,baseline,payload.selected_id,payload.place_name,payload.place_lat,payload.place_lon)
    return Response(pdf,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="ReChargeSense_results.pdf"'})
