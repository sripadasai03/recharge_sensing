import React, {useState} from 'react'
import {Search, MapPin, LoaderCircle, Navigation} from 'lucide-react'
const API=import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export default function PlaceSearch({onLocate}){
 const [query,setQuery]=useState(''); const [results,setResults]=useState([])
 const [loading,setLoading]=useState(false); const [notice,setNotice]=useState('')
 async function submit(e){
  e.preventDefault()
  if(query.trim().length<2)return
  setLoading(true);setNotice('');setResults([])
  try{
   const resp=await fetch(`${API}/api/places/search?q=${encodeURIComponent(query.trim())}&limit=4&online=true`)
   if(!resp.ok)throw new Error('Search endpoint unavailable')
   const d=await resp.json();setResults(d.results||[])
   if(!d.results?.length)setNotice('No match found. Try a nearby landmark or enter coordinates.')
  }catch(err){setNotice(err.message)}finally{setLoading(false)}
 }
 return <div className="location-search">
  <div className="between search-title"><b><Search size={15}/> Search for a place</b><small>Places and wells</small></div>
  <form className="search-form" onSubmit={submit}>
   <input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Hyderabad, Gachibowli, Golconda or coordinates" aria-label="Search monitored places or coordinates" />
   <button type="submit" disabled={loading||query.trim().length<2}>{loading?<LoaderCircle size={16}/>:<Search size={16}/>} Search</button>
  </form>
  {notice&&<p className="search-note">{notice}</p>}
  {results.length>0&&<div className="search-results" role="listbox" aria-label="Search results">
   {results.map(item=><button key={item.id} type="button" onClick={()=>{onLocate(item);setResults([]);setQuery(item.name)}}>
    <MapPin size={15}/><span>{item.label||item.name}<small>{item.kind==='coordinates'?'Entered coordinates':item.kind==='well-network-center'?'Approximate centre of available wells':['online-osm-place','verified-locality'].includes(item.kind)?'Mapped locality':'Monitoring well (coordinates unverified)'}</small></span><Navigation size={14}/>
   </button>)}
  </div>}
  <p className="search-hint">Search for a Hyderabad locality (such as Shaikpet), or click the map. Well coordinates are unverified and may be inaccurate.</p>
 </div>
}
