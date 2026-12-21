import React, {useEffect, useState} from 'react'
import {Database, Waves, CalendarDays, ExternalLink, MapPin, AlertTriangle} from 'lucide-react'
const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const fmt=(v,d=2)=>v==null?'—':Number(v).toFixed(d)

function Trend({readings}){
 if(!readings||readings.length<2)return <p className="muted small">Not enough dated measurements for a chart.</p>
 const valid=readings.filter(a=>a.level_mbgl!=null)
 if(valid.length<2)return null
 const vals=valid.map(a=>a.level_mbgl),lo=Math.min(...vals),hi=Math.max(...vals),range=hi-lo||1
 const coords=vals.map((v,i)=>`${Math.round((i/(vals.length-1))*320)},${Math.round(92-(v-lo)/range*72)}`).join(' ')
 return <div className="trend-wrap"><svg viewBox="0 0 320 105" preserveAspectRatio="none" aria-label="Recent observed well water depths" role="img"><line x1="0" y1="95" x2="320" y2="95" stroke="#bddbd2" strokeWidth="1"/><polyline points={coords} fill="none" stroke="#128a77" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"/></svg>
 <div className="between small muted"><span>{valid[0].date}</span><span>{valid.at(-1).date}</span></div><p className="search-hint">Y-axis: metres below ground level (mbgl). Higher plotted line represents greater depth below ground, not necessarily more groundwater.</p></div>
}
export default function ObservedPanel({point,focusWellId,onSeeWell}){
 const [near,setNear]=useState(null),[err,setErr]=useState(''),[chosen,setChosen]=useState(null),[history,setHistory]=useState(null)
 const [rain,setRain]=useState(null)
 useEffect(()=>{fetch(`${API}/api/rainfall/telangana?limit=14`).then(r=>r.json()).then(setRain).catch(()=>{})},[])
 useEffect(()=>{
  if(!point){setNear(null);return}
  const ctl=new AbortController();setErr('');setHistory(null);setChosen(null)
  fetch(`${API}/api/groundwater/nearby?lat=${point.lat}&lon=${point.lon}&radius_km=25&limit=8`,{signal:ctl.signal})
   .then(async r=>{if(!r.ok)throw new Error(await r.text());return r.json()})
   .then(setNear).catch(e=>{if(e.name!=='AbortError')setErr('Could not load monitoring well records')})
  return()=>ctl.abort()
 },[point?.lat,point?.lon])
 useEffect(()=>{
  const id=chosen||focusWellId
  if(!id){setHistory(null);return}
  const ctl=new AbortController()
  fetch(`${API}/api/groundwater/wells/${id}/history?limit=36`,{signal:ctl.signal})
   .then(r=>r.ok?r.json():null).then(setHistory).catch(()=>{})
  return()=>ctl.abort()
 },[focusWellId,chosen])
 const wells=near?.wells||[]
 const latest=rain?.records?.at(-1)
 return <section className="observed-section">
  <div className="observed-header"><h3><Database size={18}/> Groundwater and rainfall records</h3><span className="real-pill">Uploaded measurements</span></div>
  <div className="obs-layout">
   <div className="obs-card">
    <h4><MapPin size={15}/> Nearby monitoring wells</h4>
    <p className="obs-desc">{point?`Searching within 25 km of ${point.lat.toFixed(4)}, ${point.lon.toFixed(4)}`:'Click a map cell, select a searched monitoring location, or click anywhere on the map.'}</p>
    {err&&<p className="search-note">{err}</p>}
    {!point?<p className="muted small">No selected location.</p>:(!near?<p className="muted small">Loading nearby wells…</p>:wells.length===0?<p className="muted small">No monitoring wells found within 25 km. No reading will be guessed.</p>:<div className="wells-list">{wells.map(w=><button key={w.well_id} onClick={()=>{setChosen(w.well_id);onSeeWell?.(w)}} className={history?.well?.well_id===w.well_id?'well-selected':''}>
     <div className="between"><strong>{w.metadata_review_flag?'⚠️ ':''}{w.name}</strong><small>{fmt(w.distance_km,1)} km</small></div><small>{w.district} · Last {w.last_date}</small>
     <div className="between"><span>Depth to water (last)</span><b>{w.zero_depth_needs_review?'0.00 m (check source)':`${fmt(w.latest_level_mbgl)} m bgl`}</b></div>
    </button>)}</div>)}
    <p className="search-hint"><AlertTriangle size={12}/> Well coordinates have not been independently verified. Some zero readings may be missing-value placeholders; check the original records.</p>
   </div>
   <div className="obs-card">
    <h4><Waves size={15}/> Water level history</h4>
    {history?<><div className="between"><b>{history.well.name}</b><span>{history.well.district}</span></div><div className="well-stat"><strong>{history.well.latest_level_mbgl===0?'0.00 m (check source)':`${fmt(history.well.latest_level_mbgl)} m`}</strong><span>below ground level on {history.well.last_date}</span></div>
     <Trend readings={history.readings}/>
     <p className="obs-desc">Well ID {history.well.well_id} · {history.well.aquifer} · {history.well.records} dated observations</p>
    </>:<p className="muted small">Choose a monitoring well to view its recent measurements and historical trend.</p>}
   </div>
   <div className="obs-card">
    <h4><CalendarDays size={15}/> Telangana rainfall</h4>
    {latest?<><div className="well-stat"><strong>{fmt(latest.daily_actual_mm,1)} mm</strong><span>statewide daily actual · {latest.date}</span></div>
    <p className="obs-desc">Daily normal: {fmt(latest.daily_normal_mm,1)} mm · Monitored dates: {rain?.days_available||0}</p>
    <div className="rain-ticks">{(rain?.records||[]).slice(-10).map(r=><div key={r.date} title={`${r.date}: ${r.daily_actual_mm} mm`}><div style={{height:`${Math.min(85,Math.max(2,(r.daily_actual_mm||0)*3))}px`}}/><span>{r.date.slice(-2)}</span></div>)}</div>
    <p className="search-hint">This rainfall is for Telangana as a whole, not for the searched place.</p>
    </>:<p className="muted small">No uploaded Telangana IMD records loaded.</p>}
   </div>
  </div>
 </section>
}
