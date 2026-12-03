import React, {useEffect, useState} from 'react'
const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
export default function WellQuickInfo({point}){
 const [wells,setWells]=useState(null)
 useEffect(()=>{
  if(!point){setWells(null);return}
  const controller=new AbortController()
  setWells(null)
  fetch(`${API}/api/groundwater/nearby?lat=${encodeURIComponent(point.lat)}&lon=${encodeURIComponent(point.lon)}&radius_km=15&limit=1`,{signal:controller.signal})
   .then(r=>r.ok?r.json():null).then(x=>setWells(x?.wells||[])).catch(e=>{if(e.name!=='AbortError')setWells([])})
  return()=>controller.abort()
 },[point?.lat,point?.lon])
 if(!point)return null
 if(!wells)return <p className="quick-well-loading">Looking for nearby recorded water levels…</p>
 if(!wells.length)return <p className="quick-well-loading">There is no recorded well within 15 km of this point in the uploaded data.</p>
 const w=wells[0]
 return <div className="quick-well"><div className="quick-well-title">Nearest recorded water level</div>
  <b>{w.latest_level_mbgl==null?'Not recorded':`${Number(w.latest_level_mbgl).toFixed(2)} m below ground`}</b>
  <p>{w.name} · {Number(w.distance_km).toFixed(1)} km away</p>
  <small>Measured: {w.last_date||'date unavailable'}. This is a reading at the nearby monitoring well, not a recharge score for this place.</small>
 </div>
}
