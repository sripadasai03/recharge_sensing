"""RechargeSense API: Hyderabad maps and groundwater monitoring wells."""
from __future__ import annotations
import csv, io, json, os, sqlite3, re, requests
from pathlib import Path
from typing import Dict,Optional,Literal
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field,model_validator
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


class AssistantRequest(BaseModel):
    question:str=Field(min_length=2,max_length=1200)
    language:Literal['en','te']='en'
    location:Optional[dict]=None

class CommunityReport(BaseModel):
    type:str=Field(min_length=3,max_length=80)
    description:str=Field(min_length=5,max_length=1500)
    lat:Optional[float]=Field(default=None,ge=-90,le=90)
    lon:Optional[float]=Field(default=None,ge=-180,le=180)
    photo:Optional[str]=None

    @model_validator(mode='after')
    def paired_coordinates(self):
        if (self.lat is None)!=(self.lon is None):
            raise ValueError('Provide both latitude and longitude, or leave both blank.')
        if self.photo and (len(self.photo)>4_200_000 or not re.match(r'^data:image/(png|jpeg|webp);base64,',self.photo)):
            raise ValueError('Photo must be a PNG, JPEG or WebP image smaller than 3 MB.')
        return self

def _observations_db():
    db=sqlite3.connect(ROOT/'data'/'observations.sqlite')
    db.execute("""CREATE TABLE IF NOT EXISTS community_reports (
      report_id INTEGER PRIMARY KEY AUTOINCREMENT, report_type TEXT NOT NULL, description TEXT NOT NULL,
      lat REAL, lon REAL, photo_data_url TEXT, status TEXT NOT NULL DEFAULT 'pending_verification',
      submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    db.commit()
    return db

@app.post('/api/assistant')
def groundwater_assistant(payload:AssistantRequest):
    location=payload.location or {}
    context={k:location.get(k) for k in ('name','score','classification','factors','missing','constraints','observed') if k in location}
    is_te=payload.language=='te'
    system=("You are ReChargeSense Groundwater Assistant for a Hyderabad student research prototype. "
      "Answer only from supplied project context and general safe groundwater education. Never invent local measurements, pollution buffers, lineaments, aquifer depth, costs, or engineering dimensions. "
      "Clearly distinguish preliminary suitability index from measured recharge or groundwater prediction. Recommend qualified hydrogeologist/engineer field checks before construction. "
      "If data is missing, say so. " +
      ("IMPORTANT: Write the entire answer only in natural Telugu script. Translate every heading, label, factor name and sentence. Do not leave English sentences or English field labels; keep standard units, numbers and unavoidable scientific abbreviations only." if is_te else "Answer entirely in English."))
    gemini_key=os.environ.get('GEMINI_API_KEY','').strip()
    openai_key=os.environ.get('OPENAI_API_KEY','').strip()
    ai_error=None
    if gemini_key:
        try:
            model=os.environ.get('GEMINI_MODEL','gemini-3.8-flash')
            response=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
              headers={'x-goog-api-key':gemini_key,'Content-Type':'application/json'},
              json={'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':[{'text':f"Selected area context: {json.dumps(context,ensure_ascii=False)}\nQuestion: {payload.question}"}]}],
                    'generationConfig':{'temperature':0.2,'maxOutputTokens':700}},timeout=35)
            if response.status_code>=400:
                ai_error=f'Gemini API returned HTTP {response.status_code}'
                response.raise_for_status()
            parts=response.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])
            answer='\n'.join(part.get('text','') for part in parts if part.get('text')).strip()
            if answer:return {'answer':answer,'mode':'ai','provider':'gemini','ai_configured':True}
            ai_error='Gemini returned an empty answer'
        except requests.RequestException as exc:
            if ai_error is None:ai_error=f'Gemini request failed: {type(exc).__name__}'
            print(f'[assistant] {ai_error}')
        except (KeyError,ValueError,TypeError,IndexError) as exc:
            ai_error=f'Unexpected Gemini response: {type(exc).__name__}'
            print(f'[assistant] {ai_error}')
    elif openai_key:
        try:
            response=requests.post('https://api.openai.com/v1/chat/completions',headers={'Authorization':f'Bearer {openai_key}','Content-Type':'application/json'},
              json={'model':os.environ.get('OPENAI_MODEL','gpt-4o-mini'),'messages':[{'role':'system','content':system},{'role':'user','content':f"Selected area context: {json.dumps(context,ensure_ascii=False)}\nQuestion: {payload.question}"}],'temperature':0.2,'max_completion_tokens':700},timeout=35)
            if response.status_code>=400:
                ai_error=f'OpenAI API returned HTTP {response.status_code}'
                response.raise_for_status()
            answer=response.json()['choices'][0]['message']['content'].strip()
            if answer:return {'answer':answer,'mode':'ai','provider':'openai','ai_configured':True}
            ai_error='OpenAI returned an empty answer'
        except requests.RequestException as exc:
            if ai_error is None:ai_error=f'OpenAI request failed: {type(exc).__name__}'
            print(f'[assistant] {ai_error}')
        except (KeyError,ValueError,TypeError) as exc:
            ai_error=f'Unexpected OpenAI response: {type(exc).__name__}'
            print(f'[assistant] {ai_error}')
    else:
        ai_error='Neither GEMINI_API_KEY nor OPENAI_API_KEY is configured on this backend service'
    name=context.get('name') or ('ఎంచుకున్న ప్రాంతం' if is_te else 'the selected area')
    score=context.get('score')
    factors=context.get('factors') or {}
    missing=context.get('missing') or []
    if is_te:
        factor_names={'rainfall':'వర్షపాతం','soil':'నేల','slope':'వాలు','landcover':'భూ వినియోగం','geology':'భూగర్భ శాస్త్రం','rock':'రాతి రకం'}
        available=', '.join(factor_names.get(str(x).lower(),str(x)) for x in factors.keys()) or 'సమాచారం అందుబాటులో లేదు'
        missing_names=', '.join(factor_names.get(str(x).lower(),str(x)) for x in missing) or 'ఏవీ నమోదు కాలేదు'
        answer=f'{name} ప్రాంతానికి ReChargeSense ప్రాజెక్టులో ప్రస్తుతం అందుబాటులో ఉన్న సమాచారాన్ని మాత్రమే వివరించగలను.\n'
        if score is not None: classification=str(context.get('classification') or 'వర్గీకరణ అందుబాటులో లేదు')
        class_te={'High':'ఎక్కువ','Moderate':'మధ్యస్థం','Low':'తక్కువ','Very High':'చాలా ఎక్కువ','Very Low':'చాలా తక్కువ'}
        classification=class_te.get(classification,classification)
        answer+=f"ప్రాథమిక అనుకూలత సూచిక: {round(float(score)*100)}/100 ({classification}). ఇది రీచార్జ్ శాతం కాదు; భూగర్భజల మట్టం అంచనా కూడా కాదు.\n"
        answer+=f'అందుబాటులో ఉన్న అంశాలు: {available}. అందుబాటులో లేని అంశాలు: {missing_names}. నిర్మాణాన్ని ఎంచుకునే ముందు కాలుష్య ప్రమాదాలు, నీరు నేలలోకి ఇంకే సామర్థ్యం, వర్షాకాలంలో గరిష్ఠ భూగర్భజల మట్టం, భూగర్భ నిర్మాణం మరియు స్థల పరిమితులను స్థానిక నిపుణులతో పరిశీలించండి.'
        status=('Render బ్యాక్‌ఎండ్‌లో GEMINI_API_KEY లేదా OPENAI_API_KEY లేదు. బ్యాక్‌ఎండ్ సేవలో ఒక API కీని జోడించండి.' if not (gemini_key or openai_key) else f'AI సేవ స్పందించలేదు ({ai_error}). కీ, ఉచిత కోటా/బిల్లింగ్ మరియు మోడల్ పేరును తనిఖీ చేయండి.')
    else:
        answer=f"For {name}, I can explain only the data currently supplied to ReChargeSense.\n"
        if score is not None: answer+=f"Preliminary suitability index: {round(float(score)*100)}/100 ({context.get('classification','classification unavailable')}). This is not a recharge percentage or a forecast of groundwater levels.\n"
        answer+=f"Available factor fields: {', '.join(factors.keys()) or 'not supplied'}. Missing factors: {', '.join(missing) or 'none recorded'}. Before choosing a structure, verify contamination risks, infiltration, seasonal high water table, geology and site constraints with qualified local professionals."
        status=('No GEMINI_API_KEY or OPENAI_API_KEY is configured on the Render backend. Add one provider key and redeploy.' if not (gemini_key or openai_key) else f'AI provider did not respond ({ai_error}). Check the key, free-tier quota/billing and model name.')
    return {'answer':answer,'mode':'guided_fallback','ai_configured':bool(gemini_key or openai_key),'ai_error':ai_error,'status_message':status}

@app.post('/api/community/reports')
def create_community_report(payload:CommunityReport):
    db=_observations_db()
    try:
        cur=db.execute('INSERT INTO community_reports(report_type,description,lat,lon,photo_data_url) VALUES(?,?,?,?,?)',
          (payload.type,payload.description,payload.lat,payload.lon,payload.photo))
        db.commit()
        return {'report_id':cur.lastrowid,'status':'pending_verification','message':'Saved separately from official groundwater observations.'}
    finally: db.close()

@app.get('/api/innovation/validation')
def innovation_validation():
    db=_observations_db()
    try:
        wells=db.execute("SELECT count(*) FROM wells WHERE lat BETWEEN 17.27 AND 17.57 AND lon BETWEEN 78.31 AND 78.65 AND upper(coalesce(district,'')) IN ('HYDERABAD','RANGAREDDY','MEDCHAL')").fetchone()[0]
        rows=db.execute("""WITH yearly AS (
          SELECT l.well_id,substr(l.date,1,4) AS yr,
            AVG(CASE WHEN substr(l.date,6,2) IN ('06','07','08') THEN l.level_mbgl END) AS pre,
            AVG(CASE WHEN substr(l.date,6,2) IN ('10','11','12') THEN l.level_mbgl END) AS post
          FROM well_levels l GROUP BY l.well_id,substr(l.date,1,4)
          HAVING pre IS NOT NULL AND post IS NOT NULL
        ), paired AS (
          SELECT well_id,AVG(pre) AS pre,AVG(post) AS post,COUNT(*) AS years
          FROM yearly GROUP BY well_id
        )
        SELECT w.well_id,w.name,p.pre,p.post,p.years FROM paired p
        JOIN wells w ON w.well_id=p.well_id
        WHERE w.lat BETWEEN 17.27 AND 17.57 AND w.lon BETWEEN 78.31 AND 78.65
          AND upper(coalesce(w.district,'')) IN ('HYDERABAD','RANGAREDDY','MEDCHAL')
        ORDER BY p.years DESC,w.name""").fetchall()
        paired=[{'well_id':r[0],'name':r[1],'pre_mbgl':round(r[2],2),'post_mbgl':round(r[3],2),'change_mbgl':round(r[3]-r[2],2),'paired_years':r[4]} for r in rows]
        return {'wells':wells,'paired_wells':len(paired),'comparisons':sum(r[4] for r in rows),'examples':paired[:30],
          'method':'For each well, compare June-August and October-December averages within the same calendar year, then average only years with both seasons. Descriptive seasonal association, not causal validation.'}
    finally: db.close()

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
