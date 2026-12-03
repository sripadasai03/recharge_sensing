"""RechargeSense transparent preliminary weighted screening and scenario analysis.

The presence of real environmental observations DOES NOT mean a validated recharge
model exists. Missing factors are excluded, never filled with invented values.
"""
from __future__ import annotations

FACTORS=['rainfall','soil','slope','landcover','geology']
LABELS={'rainfall':'Rainfall','soil':'Soil properties','slope':'Terrain slope',
        'landcover':'Land use / cover','geology':'Rock / recharge conditions'}
DEFAULT_WEIGHTS={'rainfall':.22,'soil':.27,'slope':.20,'landcover':.18,'geology':.13}

def clamp(value,lo=0.,hi=1.):return max(lo,min(hi,float(value)))

def normalize_weights(weights=None):
    raw=dict(DEFAULT_WEIGHTS)
    if weights is not None:
        for k in FACTORS:
            if k in weights:raw[k]=max(0.,float(weights[k]))
    denom=sum(raw.values())
    if denom<=0:raise ValueError('At least one factor weight must be positive')
    return {k:v/denom for k,v in raw.items()}


def score_feature(feature, weights, rainfall_change=0,urbanization_change=0,real_mode=False):
    p=feature['properties']
    factors={k:(clamp(p.get('factors',{}).get(k)) if p.get('factors',{}).get(k) is not None else None) for k in FACTORS}
    if factors['rainfall'] is not None:factors['rainfall']=clamp(factors['rainfall']*(1+rainfall_change/100))
    if factors['landcover'] is not None:factors['landcover']=clamp(factors['landcover']-(urbanization_change/100)*.55)
    active=[k for k in FACTORS if factors[k] is not None]
    # Renormalize ONLY across actually available factors, never invent geology.
    denom=sum(weights[k] for k in active)
    contributions={k:(round(weights[k]/denom*factors[k],5) if k in active and denom>0 else None) for k in FACTORS}
    suitability=round(sum(v for v in contributions.values() if v is not None),4) if denom>0 else None
    flags=list(p.get('constraints',[]))
    # No accessibility bonus if not measured.
    road_access=p.get('road_access')
    rank_score=(round(.9*suitability+.1*clamp(road_access),4) if suitability is not None and road_access is not None
                else suitability)
    state=('Excluded' if flags else 'Unknown' if suitability is None else
           'High' if suitability>=.70 else 'Moderate' if suitability>=.40 else 'Low')
    output=dict(p)
    if not output.get('name') or output['name'].startswith('Hyderabad area') or output['name']==output.get('id'):
        cen=output.get('centroid')
        if cen and len(cen)>=2:
            output['name']=f'Area near {float(cen[1]):.3f}°N, {float(cen[0]):.3f}°E'
    output.update({'normalized_factors':factors,'contributions':contributions,
        'effective_weights':{k:(round(weights[k]/denom,5) if k in active and denom>0 else None) for k in FACTORS},
        'available_factors':active,'missing_factors':[k for k in FACTORS if k not in active],
        'suitability_score':suitability,'ranking_score':rank_score,
        'classification':state,'is_candidate':not flags and suitability is not None,
        'top_drivers':[LABELS[k] for k in sorted(active,key=lambda k:contributions[k],reverse=True)[:2]],
        'limiting_factors':[LABELS[k] for k in sorted(active,key=lambda k:factors[k]) if factors[k]<.7][:2],
        'rank':None,'baseline_rank':None,'rank_change':None,
        'confidence_note':('Real geospatial inputs; preliminary screening index using available factors only. Geological ratings require field assessment.'
                           if real_mode else 'SYNTHETIC DEMO — all factor values invented for software testing'),
    })
    return {'type':'Feature','geometry':feature['geometry'],'properties':output}


def _rank(features):
    eligible=sorted((f for f in features if f['properties']['is_candidate']),
                    key=lambda f:f['properties']['ranking_score'],reverse=True)
    for n,f in enumerate(eligible,1):f['properties']['rank']=n


def analyze(fc,rainfall_change=0,urbanization_change=0,weights=None):
    requested=normalize_weights(weights)
    real=bool(fc.get('metadata',{}).get('real_inputs'))
    baseline=[score_feature(f,DEFAULT_WEIGHTS,real_mode=real) for f in fc['features']]
    _rank(baseline)
    ranks={f['properties']['id']:f['properties']['rank'] for f in baseline}
    scores={f['properties']['id']:f['properties']['suitability_score'] for f in baseline}
    features=[score_feature(f,requested,rainfall_change,urbanization_change,real_mode=real) for f in fc['features']]
    _rank(features)
    for f in features:
        p=f['properties'];p['baseline_rank']=ranks[p['id']]
        p['baseline_suitability']=scores[p['id']]
        p['rank_change']=(p['baseline_rank']-p['rank'] if p['rank'] is not None and p['baseline_rank'] is not None else None)
    counts={c:sum(f['properties']['classification']==c for f in features) for c in ['High','Moderate','Low','Excluded','Unknown']}
    eligible=sorted((f['properties'] for f in features if f['properties']['is_candidate']),key=lambda p:p['rank'])
    values=[p['suitability_score'] for p in eligible]
    active=sorted({k for f in features for k in f['properties']['available_factors']})
    return {'type':'FeatureCollection','features':features,
      'metadata':{
        'demo':False,
        'data_mode':'HYDERABAD_SCREENING' if real else 'MAP_DATA_PENDING',
        'label':'Hyderabad recharge study',
        'region':fc.get('metadata',{}).get('region_label','Hyderabad pilot'),
        'weights':requested,
        'active_factors':active,'missing_factors':[k for k in FACTORS if k not in active],
        'rainfall_change_percent':rainfall_change,'urbanization_change_percent':urbanization_change,
        'ranking_formula':'0.90 * suitability + 0.10 * observed road access when present; otherwise suitability only',
        'suitability_formula':'sum(available_normalized_weights * observed-factor heuristic ratings)',
        'note':'Scenario transformations are sensitivity analyses, not forecasts. No geological recharge suitability inferred from absent observations.',
        'source_metadata':fc.get('metadata',{})},
      'summary':{'total_cells':len(features),'candidate_cells':len(eligible),'counts':counts,
        'average_score':round(sum(values)/len(values),3) if values else 0,'top_candidates':eligible[:8]}}
