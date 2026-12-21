import React, {useEffect, useMemo, useRef, useState} from 'react'
import {Droplets, MapPin, Map as MapIcon, Download, RotateCcw, ArrowRight, ArrowDown, CloudRain, Layers, Mountain, Sprout, Waves, Search, FileText, TrendingUp, TrendingDown, Minus} from 'lucide-react'
import MapPanel from './components/MapPanel.jsx'
import FactorBars from './components/FactorBars.jsx'
import PlaceSearch from './components/PlaceSearch.jsx'
import ObservedPanel from './components/ObservedPanel.jsx'
import WellQuickInfo from './components/WellQuickInfo.jsx'
import ScenarioCompareMaps from './components/ScenarioCompareMaps.jsx'
import {getScenarioInsights} from './scenarioInsights.js'
import InnovationHub from './components/InnovationHub.jsx'
import {Github,Languages} from 'lucide-react'

const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const BASE={rainfall:.22, soil:.27, slope:.20, landcover:.18, geology:.13}
const factorNames={rainfall:'Rainfall',soil:'Soil',slope:'Slope',landcover:'Land cover',geology:'Rock type'}
const scoreText=v=>v==null?'—':`${Math.round(v*100)}/100`
function inRing(ring,lon,lat){let inside=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const [xi,yi]=ring[i], [xj,yj]=ring[j];if(((yi>lat)!==(yj>lat)) && lon<(xj-xi)*(lat-yi)/(yj-yi)+xi)inside=!inside}return inside}
function inPoly(rings,lon,lat){return !!rings?.length&&inRing(rings[0],lon,lat)&&!rings.slice(1).some(r=>inRing(r,lon,lat))}
function contains(f,lon,lat){const g=f.geometry;return g?.type==='Polygon'?inPoly(g.coordinates,lon,lat):g?.type==='MultiPolygon'?g.coordinates.some(r=>inPoly(r,lon,lat)):false}

const sources=[
 {icon:<CloudRain/>,name:'Rainfall',source:'ERA5-Land rainfall maps (2023–2025), with IMD records for reference',note:'Shows how much rain the wider area receives'},
 {icon:<Layers/>,name:'Soil',source:'ISRIC SoilGrids',note:'Shows sand and clay content'},
 {icon:<Mountain/>,name:'Slope',source:'SRTM elevation data',note:'Shows how flat or steep the land is'},
 {icon:<Sprout/>,name:'Land cover',source:'ESA WorldCover',note:'Shows buildings, greenery, open land and water'},
 {icon:<Waves/>,name:'Water levels',source:'Telangana groundwater monitoring records',note:'Shows the readings taken at monitoring wells'},
]

export default function App(){
 const [tab,setTab]=useState('home')
 const [language,setLanguage]=useState('en')
 const comparisonMapsRef=useRef(null)
 const [data,setData]=useState(null)
 const [baselineData,setBaselineData]=useState(null)
 const [compareId,setCompareId]=useState('')
 const [resetVersion,setResetVersion]=useState(0)
 const [error,setError]=useState('')
 const [selectedId,setSelectedId]=useState('')
 const [searchPoint,setSearchPoint]=useState(null)
 const [focusWellId,setFocusWellId]=useState(null)
 const [jump,setJump]=useState(0)
 const [layer,setLayer]=useState('suitability')
 const [rain,setRain]=useState(0)
 const [urban,setUrban]=useState(0)
 const [weights,setWeights]=useState({...BASE})
 const [changeMode,setChangeMode]=useState('baseline')
 const [downloading,setDownloading]=useState('')
 const payload=useMemo(()=>({
  rainfall_change:['rainfall','combined'].includes(changeMode)?rain:0,
  urbanization_change:['urban','combined'].includes(changeMode)?urban:0,
  weights:['weights','combined'].includes(changeMode)?weights:null,
 }),[changeMode,rain,urban,weights])
 useEffect(()=>{
  const c=new AbortController()
  fetch(`${API}/api/analyze`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:c.signal})
   .then(async r=>{if(!r.ok)throw Error('The map could not load');return r.json()})
   .then(res=>{setData(res);setError('');setSelectedId(old=>old||res.summary?.top_candidates?.[0]?.id||'')})
   .catch(e=>{if(e.name!=='AbortError')setError('Could not load scoring information. Check the API connection and deployed score map.')})
  return ()=>c.abort()
 },[payload])
 useEffect(()=>{
  const controller=new AbortController()
  fetch(`${API}/api/analyze`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',signal:controller.signal})
   .then(r=>{if(!r.ok)throw new Error('Baseline unavailable');return r.json()})
   .then(setBaselineData).catch(()=>{})
  return ()=>controller.abort()
 },[])
 const hasMap=!!data?.features?.length
 const pointInPilot=!!searchPoint && searchPoint.lat>=17.27 && searchPoint.lat<=17.57 && searchPoint.lon>=78.31 && searchPoint.lon<=78.65
 const sites=data?.features?.map(f=>f.properties)||[]
 const selected=sites.find(p=>p.id===selectedId)
 const candidates=sites.filter(p=>p.is_candidate)
 const observedPoint=searchPoint||(selected?.centroid?{lat:selected.centroid[1],lon:selected.centroid[0],name:selected.name}:null)
 function chooseSite(id){setSelectedId(id);setSearchPoint(null);setFocusWellId(null);setJump(x=>x+1);setTab('water')}
 function choosePlace(place){
  const lat=Number(place.lat),lon=Number(place.lon)
  if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return
  const matched=data?.features?.find(f=>contains(f,lon,lat))
  setSelectedId(matched?.properties?.id||'')
  setFocusWellId(place.well_id||null)
  setSearchPoint({lat,lon,name:place.name||'Selected place',kind:place.kind||'search',accuracy:place.accuracy??null})
  setJump(x=>x+1);setTab('water')
 }
 async function download(format='csv'){
  setDownloading(format);setError('')
  try{
   const isPdf=format==='pdf'
   const body=isPdf?{
    ...payload,selected_id:(tab==='future'?comparisonId:selectedId)||null,
    place_name:tab==='future'?(after?.name||before?.name||null):(searchPoint?.name||selected?.name||null),
    place_lat:tab==='future'?null:(searchPoint?.lat??null),place_lon:tab==='future'?null:(searchPoint?.lon??null)
   }:payload
   const r=await fetch(`${API}/api/report.${format}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   if(!r.ok)throw Error(`Could not create the ${format.toUpperCase()} report`)
   const url=URL.createObjectURL(await r.blob());const a=document.createElement('a')
   a.href=url;a.download=format==='pdf'?'ReChargeSense_results.pdf':'ReChargeSense_Hyderabad.csv'
   document.body.appendChild(a);a.click();a.remove()
   setTimeout(()=>URL.revokeObjectURL(url),800)
  }catch(e){setError(e.message)}finally{setDownloading('')}
 }
 function clearSearchSelection(){setSelectedId('');setSearchPoint(null);setFocusWellId(null)}
 function resetMap(){clearSearchSelection();setResetVersion(v=>v+1)}
 const comparisonId=compareId||selectedId||baselineData?.summary?.top_candidates?.[0]?.id||''
 const before=baselineData?.features?.find(f=>f.properties.id===comparisonId)?.properties
 const after=data?.features?.find(f=>f.properties.id===comparisonId)?.properties
 const insights=useMemo(()=>getScenarioInsights(baselineData,data,comparisonId),[baselineData,data,comparisonId])
 const difference=(before?.suitability_score!=null&&after?.suitability_score!=null)
     ?(after.suitability_score-before.suitability_score)*100:null
 const reset=()=>{setRain(0);setUrban(0);setWeights({...BASE});setChangeMode('baseline')}
 function viewFutureResults(){
  // The results are already on this page: jump to the synchronized before/after maps.
  const section=comparisonMapsRef.current
  if(!section)return
  section.focus({preventScroll:true})
  section.scrollIntoView({behavior:'smooth',block:'start'})
 }
 function applyScenario(type){
  setWeights({...BASE})
  if(type==='dry'){setRain(-20);setUrban(0);setChangeMode('rainfall')}
  else if(type==='built'){setRain(0);setUrban(25);setChangeMode('urban')}
  else if(type==='both'){setRain(-20);setUrban(25);setChangeMode('combined')}
  else reset()
 }
 const activeScenario=changeMode!=='baseline' && (payload.rainfall_change!==0||payload.urbanization_change!==0||
  (payload.weights&&Object.keys(BASE).some(k=>Math.abs(payload.weights[k]-BASE[k])>.00001)))
 return <div className="site">
  <header className="header"><button className="logo logo-button" onClick={()=>setTab('home')}><span className="logo-mark"><Droplets size={21}/></span><div><b>ReChargeSense</b><small>Groundwater recharge planning</small></div></button><div className="header-actions"><div className="header-language"><Languages size={15}/><button className={language==='en'?'active':''} onClick={()=>setLanguage('en')}>EN</button><span>|</span><button className={language==='te'?'active':''} onClick={()=>setLanguage('te')}>తెలుగు</button></div><a className="github-link" href="https://github.com/sripadasai03/recharge_sensing" target="_blank" rel="noreferrer" aria-label="Open ReChargeSense GitHub repository"><Github size={17}/> GitHub</a></div></header>
  <nav className="tabs" aria-label="Pages">
   {[['home',language==='te'?'హోమ్':'Home'],['water',language==='te'?'నీటి స్కోరింగ్':'Water scoring'],['future',language==='te'?'భవిష్యత్తు':'For future'],['tools',language==='te'?'సాధనాలు & పరిశోధన':'Tools & research']].map(([key,name])=><button key={key} className={tab===key?'current':''} onClick={()=>setTab(key)}>{name}</button>)}
  </nav>
  {tab==='home'&&<main className="content home-content">
   <div className="home-hero"><div className="home-tag">Groundwater project · Hyderabad</div><h1>ReChargeSense</h1><h2>An Explainable GeoAI-Based Groundwater Recharge Planning and Decision Support System</h2><p>Find places that could be suitable for helping rainwater enter the ground.</p><button className="hero-button" onClick={()=>setTab('water')}>Check a place <ArrowRight size={17}/></button></div>
   <div className="home-info"><section className="panel home-card"><h2>What do we do?</h2><p>We study rainfall, soil, slope and land cover to find areas that may be useful for groundwater recharge. You can search for a place, check its score and see nearby groundwater well readings.</p></section>
    <section className="panel home-card"><h2>Why is it useful?</h2><p>Groundwater is important for homes, farms and daily life. Our website brings different maps and water records together, making it easier to compare areas before planning groundwater recharge work.</p></section></div>
   <section className="panel resources"><h2>Where do we get the data?</h2><p className="muted">We use public map datasets and groundwater records.</p><div className="source-grid">{sources.map(s=><article className="source-item" key={s.name}><span className="source-icon">{s.icon}</span><div><h3>{s.name}</h3><p>{s.note}</p><small>{s.source}</small></div></article>)}</div><p className="source-note">The score is a first look at the area, not a final decision about constructing a recharge pit. Ground checks are still needed before planning construction.</p></section>
   <div className="home-credit"><span>– By</span><strong>Team RenewCrew</strong></div>
  </main>}
  {tab==='water'&&<main className="content">
   <div className="intro"><div><h1>Water scoring</h1><p>Search for a place or click the map to see its water-related information.</p></div>{hasMap&&<div className="export-actions">
     <button className="report-btn" onClick={()=>download('csv')} disabled={!!downloading}><Download size={16}/> {downloading==='csv'?'Preparing…':'Download CSV'}</button>
     <button className="report-btn primary-export" onClick={()=>download('pdf')} disabled={!!downloading}><FileText size={16}/> {downloading==='pdf'?'Preparing…':'Download PDF'}</button>
    </div>}</div>
   {error&&<p className="error-msg">{error}</p>}
   <PlaceSearch onLocate={choosePlace} onStartSearch={clearSearchSelection}/>
   <div className="main-grid"><section className="panel"><div className="panel-head"><div><h2><MapIcon size={18}/> Map</h2><p>Choose an area to view its score.</p></div></div>
    <MapPanel data={data} selectedId={selectedId} onSelect={chooseSite} layer={layer} setLayer={setLayer} jumpTo={jump} searchPoint={searchPoint} onReset={resetMap} resetVersion={resetVersion} onMapClick={(lat,lon)=>choosePlace({lat,lon,name:`${lat.toFixed(4)}, ${lon.toFixed(4)}`})}/>
    {!hasMap&&<div className="no-map"><strong>Area scores are not ready yet</strong><p>The Python server needs <code>data/real_sites.geojson</code> with processed Hyderabad scoring cells. You can still search monitoring records.</p></div>}
   </section>
   <section className="panel results"><div className="panel-head"><div><h2><MapPin size={18}/> Place details</h2><p>{searchPoint?.name||selected?.name||'Choose a place on the map'}</p></div></div>
    {searchPoint?.kind==='device-location'&&<div className="location-status">Your approximate current position · Device accuracy ±{Math.round(searchPoint.accuracy||0)} m · Scores apply to the enclosing grid cell.</div>}
    {selected? <><div className="score-row"><div className="score-number">{scoreText(selected.suitability_score)}</div><div><b>{selected.classification} suitability</b><span>{selected.rank?`Position ${selected.rank} in the study area`:'Not ranked'}</span></div></div>
      <div className="cell-note">This is the score of the surrounding map cell, not a measurement at the exact searched point.</div>
      <h3>How is the score calculated?</h3><FactorBars site={selected}/>
      <div className="result-points"><p><b>Good points:</b> {selected.top_drivers.join(', ')||'—'}</p><p><b>Needs checking:</b> {selected.limiting_factors.join(', ')||'Nothing flagged from available factors'}</p>{selected.constraints?.length>0&&<p><b>Area limits:</b> {selected.constraints.join(', ')}</p>}</div>
      <div className="small-info"><b>Score uses:</b> {(selected.available_factors||[]).map(k=>factorNames[k]).join(', ')||'none'}. {(selected.missing_factors||[]).length>0?` To improve the result: add ${selected.missing_factors.map(k=>factorNames[k]).join(', ')}.`: ''} This score uses the maps we have, not all five factors. It cannot confirm a recharge site.</div>
     </>: <div className="empty-panel"><MapPin size={28}/><h3>{searchPoint?'No score for this place yet':'Select a place'}</h3><p>{searchPoint?(hasMap?(pointInPilot?'No scored cell covers these coordinates. Check the selected location.':'This location is outside the scored Hyderabad pilot area. Choose a Hyderabad locality inside the mapped coverage.'):'The server has not loaded the processed scoring map yet. Check the deployed data/real_sites.geojson file.'):'Search above or click anywhere on the map.'}</p><WellQuickInfo point={observedPoint}/></div>}
   </section></div>
   <ObservedPanel point={observedPoint} focusWellId={focusWellId}/>
   <section className="panel table-panel"><h2>Areas with the highest scores</h2><p className="muted">These are nearby map areas. Tap Show to view the location and its score.</p>{candidates.length?<div className="table-scroll"><table><thead><tr><th>Area</th><th>Score</th><th>Level</th><th></th></tr></thead><tbody>{(data?.summary?.top_candidates||[]).map(p=><tr key={p.id}><td>{p.name || `Area near ${p.centroid?.[1]?.toFixed(3)}°N, ${p.centroid?.[0]?.toFixed(3)}°E`}</td><td>{scoreText(p.suitability_score)}</td><td>{p.classification}</td><td><button className="link-btn" onClick={()=>chooseSite(p.id)}>Show</button></td></tr>)}</tbody></table></div>:<p className="muted">The list will appear after the Hyderabad land-cover and elevation maps have been processed.</p>}</section>
  </main>}
  {tab==='tools'&&<InnovationHub selected={selected} sites={sites} geoData={data} language={language} onLanguageChange={setLanguage}/> }
  {tab==='future'&&<main className="content"><div className="intro"><div><h1>For future</h1><p>Try environmental assumptions and compare two synchronized maps, factor contributions, and planning insights.</p></div></div>{error&&<p className="error-msg">{error}</p>}
   <div className="future-layout"><section className="panel scenario-panel"><h2>What would you like to change?</h2><p className="muted">Change the assumptions and compare the original and updated scores alongside each other.</p>
    <div className="scenario-presets"><span>Quick scenarios</span><div><button onClick={()=>applyScenario('dry')}>20% less rain</button><button onClick={()=>applyScenario('built')}>More built-up land</button><button onClick={()=>applyScenario('both')}>Combined changes</button></div></div>
    <label>Choose a change<select value={changeMode} onChange={e=>setChangeMode(e.target.value)}><option value="baseline">No changes</option><option value="rainfall">More or less rain</option><option value="urban">More buildings</option><option value="weights">Change score importance</option><option value="combined">Change everything</option></select></label>
    {['rainfall','combined'].includes(changeMode)&&<label>Rainfall change: <b>{rain>0?'+':''}{rain}%</b><input type="range" min="-40" max="40" step="5" value={rain} onChange={e=>setRain(Number(e.target.value))}/></label>}
    {['urban','combined'].includes(changeMode)&&<label>More built-up land: <b>+{urban}%</b><input type="range" min="0" max="50" step="5" value={urban} onChange={e=>setUrban(Number(e.target.value))}/></label>}
    {['weights','combined'].includes(changeMode)&&<><p className="weight-help">These are relative priorities; the backend normalizes them to a total of 100%.</p><div className="weight-grid">{Object.entries(weights).map(([k,v])=><label key={k}>{factorNames[k]}: <b>{Math.round(v*100)}%</b><input type="range" min="0" max="50" step="5" value={Math.round(v*100)} onChange={e=>setWeights(w=>({...w,[k]:+e.target.value/100}))}/></label>)}</div></>}
    <div className="future-actions"><button className="plain-btn" onClick={reset}><RotateCcw size={15}/> Reset</button><button type="button" className="hero-button" aria-controls="future-comparison-maps" onClick={viewFutureResults}>View results <ArrowDown size={16}/></button></div>
   </section><section className="panel future-explain scenario-compare">
    <div className="scenario-compare-head"><div><h2>Before vs After</h2><p className="muted">Compare the same scoring cell under both assumptions.</p></div><button className="mini-export" onClick={()=>download('pdf')} disabled={!!downloading}><FileText size={15}/> PDF</button></div>
    <label className="compare-location-label">Compare an area
      <select value={comparisonId} onChange={e=>setCompareId(e.target.value)}>
       {(baselineData?.features||[]).map(f=><option key={f.properties.id} value={f.properties.id}>{f.properties.name||f.properties.id}</option>)}
      </select>
    </label>
    {before&&after? <>
      <div className="scenario-score-pair">
       <div className="scenario-score-card"><span>Original score</span><strong>{scoreText(before.suitability_score)}</strong><small>{before.classification}</small></div>
       <div className="scenario-score-arrow">→</div>
       <div className="scenario-score-card after"><span>New scenario</span><strong>{scoreText(after.suitability_score)}</strong><small>{after.classification}</small></div>
      </div>
      <div className={`scenario-delta ${difference>0.01?'positive':difference<-.01?'negative':''}`}>
       {difference==null?<Minus size={18}/>:difference>0.01?<TrendingUp size={18}/>:difference<-.01?<TrendingDown size={18}/>:<Minus size={18}/>}
       {difference==null?'No comparable score':`${difference>0?'+':''}${difference.toFixed(2)} points`}
       <span>from the baseline</span>
      </div>
      <h3>Factor contribution changes</h3>
      <div className="factor-comparison">
       {Object.keys(factorNames).map(k=>{
        const old=before.contributions?.[k],now=after.contributions?.[k]
        const d=old!=null&&now!=null?(now-old)*100:null
        return <div className="factor-comparison-row" key={k}>
         <span>{factorNames[k]}</span>
         <span>{old==null?'—':(old*100).toFixed(1)} → {now==null?'—':(now*100).toFixed(1)} pts</span>
         <b className={d>0.01?'positive':d<-.01?'negative':''}>{d==null?'—':`${d>0?'+':''}${d.toFixed(1)}`}</b>
        </div>
       })}
      </div>
      <p className="scenario-explain-note">The difference comes from the adjusted rainfall, built-up assumption, or factor weights. An excluded cell remains subject to its mapped restrictions even if its numerical index changes.</p>
    </>:<p className="muted">Loading baseline and scenario results…</p>}
    <div className="future-example"><b>How to use</b><p>Select a grid area, try one or more changes, and move the sliders. The two maps and factor breakdown update using the same cell and assumptions.</p></div>
    <p className="small-info">These are what-if sensitivity calculations, not predictions of future groundwater levels.</p>
   </section></div>
   <section id="future-comparison-maps" className="future-comparison-anchor" aria-label="Before and after scenario maps" tabIndex={-1} ref={comparisonMapsRef}>
    {baselineData&&data?.features?.length>0?<>
    <ScenarioCompareMaps baseline={baselineData} scenario={data} selectedId={comparisonId} onSelect={setCompareId}/>
    <section className="panel planning-panel" aria-label="Scenario planning insights">
     <div className="planning-heading"><div><h2>Scenario-based planning insights</h2><p className="muted">Interpret the selected cell and how the pilot map responds to your assumptions.</p></div><span className="scenario-state-label">{activeScenario?'Modified assumptions':'Baseline assumptions'}</span></div>
     <div className="planning-metrics">
      <div><span>Cells changed by ≥0.5 points</span><strong>{insights.affected} <small>/ {data.features.length}</small></strong></div>
      <div><span>Classification changes</span><strong>{insights.classesChanged}</strong></div>
      <div><span>Selected cell score change</span><strong>{insights.deltaPoints==null?'—':`${insights.deltaPoints>0?'+':''}${insights.deltaPoints.toFixed(2)}`} <small>points</small></strong></div>
     </div>
     <div className="planning-insights-grid">{insights.insights.map((item,i)=><div className="planning-insight" key={i}><span className="insight-dot">{i+1}</span><p>{item}</p></div>)}</div>
     <p className="scenario-disclaimer">These comparisons describe a sensitivity test of a preliminary weighted index. Built-up change adjusts a rating; it does not model future buildings, recharge volume, or groundwater levels. Decisions about recharge structures require field investigation.</p>
    </section>
   </>:<section className="panel scenario-map-panel" aria-live="polite"><h2>Before & after on the map</h2><p className="muted">Loading the comparison maps and their results…</p></section>}
   </section>
  </main>}
 </div>
}
