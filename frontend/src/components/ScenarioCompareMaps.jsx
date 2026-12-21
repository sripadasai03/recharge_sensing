import React, {useCallback, useEffect, useMemo, useState} from 'react'
import {MapContainer, TileLayer, GeoJSON, CircleMarker, Tooltip, useMap, useMapEvents} from 'react-leaflet'
import {Layers3, MapPinned} from 'lucide-react'
import {factorLabels} from '../scenarioInsights.js'
import L from 'leaflet'

const CENTER=[17.41,78.475]
const baseStyles={
  streets:{url:'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'},
  satellite:{url:'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', attribution:'Imagery &copy; Esri, Maxar, Earthstar Geographics and GIS User Community'}
}
const clamp=(x)=>Math.max(0,Math.min(1,x))
function mix(a,b,t){return '#'+a.map((v,i)=>Math.round(v+(b[i]-v)*t).toString(16).padStart(2,'0')).join('')}
// Use a continuous screening-index ramp: small changes are visible even within one class.
function scoreColor(v){if(v==null)return '#9da9ac'; const t=clamp(v);return t<.5?mix([222,104,90],[233,184,88],t*2):mix([233,184,88],[34,148,113],(t-.5)*2)}
function colorOf(p,layer){
 if(p.classification==='Excluded')return '#98a3ac'
 if(layer==='score')return scoreColor(p.suitability_score)
 return scoreColor(p.normalized_factors?.[layer])
}
function safe(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function Synchronize({viewport,onChange}){
 const map=useMap()
 useMapEvents({moveend(){const center=map.getCenter();onChange({lat:center.lat,lon:center.lng,zoom:map.getZoom()})}})
 useEffect(()=>{
  const c=map.getCenter()
  if(map.getZoom()!==viewport.zoom||map.distance(c,[viewport.lat,viewport.lon])>5){
   map.setView([viewport.lat,viewport.lon],viewport.zoom,{animate:false})
  }
 },[map,viewport])
 useEffect(()=>{map.invalidateSize()},[map])
 return null
}
function CompareMap({kind,data,selectedId,onSelect,basemap,layer,viewport,onViewportChange}){
 const features=data?.features||[]
 const selected=features.find(f=>f.properties.id===selectedId)?.properties
 const geo=useMemo(()=>({type:'FeatureCollection',features}),[features])
 const scenarioKey=data?.metadata?`${data.metadata.rainfall_change_percent}-${data.metadata.urbanization_change_percent}-${Object.values(data.metadata.weights||{}).join(':')}`:'empty'
 const style=(f)=>{
  const selectedCell=f.properties.id===selectedId
  return {color:selectedCell?'#153d56':basemap==='satellite'?'#ffffff':'#f5fcf8',weight:selectedCell?3.5:1.15,
   fillColor:colorOf(f.properties,layer),fillOpacity:basemap==='satellite'?(selectedCell?.76:.56):(selectedCell?.91:.81)}
 }
 const each=(feature,polygon)=>{
  const p=feature.properties
  polygon.on({click(e){L.DomEvent.stopPropagation(e);onSelect(p.id)},mouseover(){polygon.setStyle({weight:3})},mouseout(){polygon.setStyle(style(feature))}})
  polygon.bindTooltip(`<b>${safe(p.name||p.id)}</b><br>${safe(p.classification)} · ${p.suitability_score!=null?Math.round(p.suitability_score*100)+'/100':'No score'}`,{sticky:true,direction:'top'})
 }
 return <div className="compare-map-card">
  <div className="compare-map-label"><div><small>{kind==='baseline'?'BASELINE':'SCENARIO'}</small><strong>{kind==='baseline'?'Original conditions':'With your changes'}</strong></div><span>{selected?.suitability_score!=null?`${Math.round(selected.suitability_score*100)}/100`:'—'} <em>{selected?.classification||'Unknown'}</em></span></div>
  <MapContainer className="scenario-map" center={CENTER} zoom={11} scrollWheelZoom={true} zoomControl={true} preferCanvas={true}>
   <TileLayer {...baseStyles[basemap]} maxZoom={19}/>
   <GeoJSON data={geo} style={style} onEachFeature={each} key={`${kind}-${selectedId}-${layer}-${scenarioKey}`}/>
   {selected?.centroid&&<CircleMarker center={[selected.centroid[1],selected.centroid[0]]} radius={5} pathOptions={{color:'#123d51',fillColor:'#fff',fillOpacity:1,weight:2}}><Tooltip>Selected scoring-cell centre</Tooltip></CircleMarker>}
   <Synchronize viewport={viewport} onChange={onViewportChange}/>
  </MapContainer>
 </div>
}
export default function ScenarioCompareMaps({baseline,scenario,selectedId,onSelect}){
 const [basemap,setBasemap]=useState('streets')
 const [layer,setLayer]=useState('score')
 const [viewport,setViewport]=useState({lat:CENTER[0],lon:CENTER[1],zoom:11})
 const factors=baseline?.metadata?.active_factors||[]
 const changeViewport=useCallback(view=>setViewport(old=>
  old.zoom===view.zoom&&Math.abs(old.lat-view.lat)<.00001&&Math.abs(old.lon-view.lon)<.00001?old:view),[])
 const selected=baseline?.features?.find(f=>f.properties.id===selectedId)?.properties
 useEffect(()=>{
  if(!selected?.centroid)return
  const [lon,lat]=selected.centroid
  setViewport(old=>Math.abs(old.lat-lat)<.00001&&Math.abs(old.lon-lon)<.00001&&old.zoom===12?old:{lat,lon,zoom:12})
 },[selectedId,selected?.centroid?.[0],selected?.centroid?.[1]])
 return <section className="panel scenario-map-panel">
  <div className="scenario-map-heading"><div><h2><Layers3 size={18}/> Before & after on the map</h2><p>Drag or zoom either map; both stay aligned. Select any colored cell to compare the same area.</p></div><div className="scenario-map-options">
   <label>Base map<select value={basemap} onChange={e=>setBasemap(e.target.value)}><option value="streets">Streets</option><option value="satellite">Satellite</option></select></label>
   <label>Map colors<select value={layer} onChange={e=>setLayer(e.target.value)}><option value="score">Suitability index</option>{factors.map(k=><option value={k} key={k}>{factorLabels[k]||k}</option>)}</select></label>
   <button type="button" className="plain-btn" onClick={()=>setViewport({lat:CENTER[0],lon:CENTER[1],zoom:11})}><MapPinned size={15}/> Full area</button>
  </div></div>
  <div className="scenario-maps-grid">
   <CompareMap kind="baseline" data={baseline} selectedId={selectedId} onSelect={onSelect} basemap={basemap} layer={layer} viewport={viewport} onViewportChange={changeViewport}/>
   <CompareMap kind="scenario" data={scenario} selectedId={selectedId} onSelect={onSelect} basemap={basemap} layer={layer} viewport={viewport} onViewportChange={changeViewport}/>
  </div>
  <div className="scenario-gradient-legend"><span>{layer==='score'?'Lower screening index':'Lower factor rating'}</span><i aria-hidden="true"/><span>{layer==='score'?'Higher screening index':'Higher factor rating'}</span><small>Grey = excluded / unavailable. Colors are a relative index, not measured groundwater quantities.</small></div>
 </section>
}
