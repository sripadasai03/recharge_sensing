import React, {useEffect, useState} from 'react'
import {Search, MapPin, LoaderCircle, Navigation, Info} from 'lucide-react'
const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export default function PlaceSearch({onLocate,onStartSearch}){
 const [query,setQuery]=useState('')
 const [results,setResults]=useState([])
 const [suggestions,setSuggestions]=useState([])
 const [loading,setLoading]=useState(false)
 const [notice,setNotice]=useState('')
 const [showSuggestions,setShowSuggestions]=useState(false)
 const [locating,setLocating]=useState(false)
 useEffect(()=>{
  const term=query.trim()
  if(term.length<2||!showSuggestions){setSuggestions([]);return}
  const controller=new AbortController()
  const timer=setTimeout(()=>{
   fetch(`${API}/api/places/suggestions?q=${encodeURIComponent(term)}&limit=4`,{signal:controller.signal})
    .then(r=>r.ok?r.json():{results:[]}).then(d=>setSuggestions(d.results||[])).catch(()=>{})
  },230)
  return ()=>{clearTimeout(timer);controller.abort()}
 },[query,showSuggestions])
 function choose(item){onLocate(item);setResults([]);setSuggestions([]);setQuery(item.name);setNotice('');setShowSuggestions(false)}
 async function submit(e){
  e.preventDefault()
  if(query.trim().length<2)return
  setLoading(true);setNotice('');setResults([]);setSuggestions([]);setShowSuggestions(false)
  onStartSearch?.()
  try{
   const resp=await fetch(`${API}/api/places/search?q=${encodeURIComponent(query.trim())}&limit=4&online=true`)
   if(!resp.ok)throw new Error('Place search is temporarily unavailable. You can still select any point by clicking the map.')
   const d=await resp.json()
   const matches=d.results||[]
   if(matches.length===1){choose(matches[0]);return}
   setResults(matches)
   if(!matches.length)setNotice('We could not confirm that name inside the Hyderabad scoring grid. Try a nearby landmark, latitude/longitude, or click any grid location on the map.')
  }catch(err){setNotice(err.message||'Could not search places. Use the map or coordinates.')}
  finally{setLoading(false)}
 }
 async function useCurrentLocation(){
  setNotice('');setResults([]);setSuggestions([]);setShowSuggestions(false)
  if(!window.isSecureContext){setNotice('Location needs HTTPS. Open your public secure site, or localhost for local testing.');return}
  if(!('geolocation' in navigator)){setNotice('This browser does not support location sharing. Enter coordinates or choose a point on the map.');return}
  setLocating(true)
  navigator.geolocation.getCurrentPosition(
   ({coords})=>{
    setLocating(false)
    const lat=coords.latitude,lon=coords.longitude
    setQuery('My current location')
    onLocate({lat,lon,name:'My current location',kind:'device-location',accuracy:coords.accuracy})
    if(lat<17.27||lat>17.57||lon<78.31||lon>78.65){
     setNotice('Your device appears to be outside the processed Hyderabad study area. The map can show your location, but a recharge score may not be available.')
    }else{
     setNotice(`Location located (approximate accuracy ±${Math.round(coords.accuracy)} m). Your score refers to the surrounding mapped cell, not the exact spot.`)
    }
   },
   err=>{
    setLocating(false)
    const message=err.code===1?'Location permission was denied. Allow location access in your browser settings or use map search.':
      err.code===2?'Your device could not determine its location. Try again with location services enabled.':
      'Location request timed out. Try again or use the map.'
    setNotice(message)
   },
   {enableHighAccuracy:true,timeout:15000,maximumAge:60000}
  )
 }
 const shown=results.length?results:showSuggestions?suggestions:[]
 return <div className="location-search">
  <div className="between search-title"><b><Search size={15}/> Search for a place</b><small>Hyderabad mapped area</small></div>
  <form className="search-form" onSubmit={submit}>
   <input value={query} onChange={e=>{setQuery(e.target.value);setResults([]);setNotice('');setShowSuggestions(true)}}
    onFocus={()=>setShowSuggestions(true)} placeholder="Search any Hyderabad locality or enter lat, lon" aria-label="Search for a Hyderabad place or coordinates" autoComplete="off" />
   <button type="submit" disabled={loading||query.trim().length<2}>{loading?<LoaderCircle size={16}/>:<Search size={16}/>} Search</button>
   <button type="button" className="current-location-btn" onClick={useCurrentLocation} disabled={locating} aria-label="Use my current location">{locating?<LoaderCircle size={16} className="spin"/>:<Navigation size={16}/>} {locating?'Locating…':'Use my location'}</button>
  </form>
  {loading&&<p className="search-hint" role="status">Looking up the place within the study area…</p>}
  {notice&&<p className="search-note" role="status">{notice}</p>}
  {shown.length>0&&<div className="search-results" aria-label={results.length?'Place search results':'Locality suggestions'}>
   {shown.map((item,i)=><button key={`${item.id}-${i}`} type="button" onClick={()=>choose(item)}>
    <MapPin size={15}/><span>{item.label||item.name}<small>{item.kind==='coordinates'?'Coordinates':item.kind==='approximate-locality'?'Approximate locality centre':item.kind==='well'?'Monitoring well (location unverified)':'Place reference point'} {item.lat!=null&&item.lon!=null?`· ${Number(item.lat).toFixed(4)}, ${Number(item.lon).toFixed(4)}`:''}</small></span><Navigation size={14}/>
   </button>)}
  </div>}
  <p className="search-hint"><Info size={13}/> Your browser will ask permission before accessing your location. Coordinates are used to identify the scoring cell and request nearby groundwater records. Once a place is found, its exact coordinates are matched to the existing scoring grid. If an online name is unavailable, enter coordinates or click the map. Scores are grid-level estimates, not property-level measurements.</p>
 </div>
}
