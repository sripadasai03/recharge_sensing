import React, {useEffect, useMemo, useState} from 'react'
import {MapContainer, TileLayer, GeoJSON, Marker, CircleMarker, Tooltip, ScaleControl, useMap, useMapEvents} from 'react-leaflet'
import {Crosshair, RotateCcw, ChevronDown, ChevronUp, Map as MapIcon} from 'lucide-react'
import L from 'leaflet'

const palette={High:'#238e73',Moderate:'#e6ab4a',Low:'#e4756a',Excluded:'#9aa4ac'}
export const factorLabels={rainfall:'Rainfall',soil:'Soil',slope:'Slope',landcover:'Land cover',geology:'Rock type'}
const STUDY_BOUNDS=[[17.27,78.31],[17.57,78.65]]
function ramp(v){if(v==null)return '#9aa4ac';if(v>=.75)return '#16866c';if(v>=.55)return '#5cb4a0';if(v>=.35)return '#e6ac4b';return '#e5746b'}
const safe=value=>String(value??'').replace(/[&<>"']/g, char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))
const searchPin=L.divIcon({className:'point-pin',html:'<span class="searched-pin">📍</span>',iconSize:[30,36],iconAnchor:[15,32]})
const devicePin=L.divIcon({className:'point-pin',html:'<span class="device-pin"><span></span></span>',iconSize:[28,28],iconAnchor:[14,14]})
function ClickAnywhere({onMapClick}){useMapEvents({click(e){onMapClick?.(e.latlng.lat,e.latlng.lng)}});return null}
function FlyTo({selected,searchPoint,jumpTo}){
 const map=useMap()
 useEffect(()=>{
  if(!jumpTo)return
  map.invalidateSize()
  if(searchPoint&&Number.isFinite(searchPoint.lat)&&Number.isFinite(searchPoint.lon)){
   map.flyTo([searchPoint.lat,searchPoint.lon],13,{duration:.55})
  }else if(selected?.centroid){
   const [lon,lat]=selected.centroid
   map.flyTo([lat,lon],13,{duration:.55})
  }
 },[map,jumpTo,selected?.id,searchPoint?.lat,searchPoint?.lon])
 return null
}
function ResetViewport({resetVersion}){
 const map=useMap()
 useEffect(()=>{
  if(resetVersion){map.invalidateSize();map.fitBounds(STUDY_BOUNDS,{padding:[16,16],maxZoom:12,animate:true})}
 },[map,resetVersion])
 return null
}
export default function MapPanel({data,selectedId,onSelect,layer,setLayer,jumpTo,searchPoint,onMapClick,onReset,resetVersion=0}){
 const [basemap,setBasemap]=useState('streets')
 const [legendOpen,setLegendOpen]=useState(true)
 const features=data?.features||[]
 const selected=features.find(f=>f.properties.id===selectedId)?.properties
 const geo=useMemo(()=>({type:'FeatureCollection',features}),[features])
 const key=`${selectedId}-${layer}-${basemap}-${data?.metadata?.rainfall_change_percent}-${data?.metadata?.urbanization_change_percent}-${Object.values(data?.metadata?.weights||{}).join('-')}`
 const style=(feature)=>{
  const p=feature.properties
  const chosen=p.id===selectedId
  const fill=p.classification==='Excluded'?palette.Excluded:layer==='suitability'?(palette[p.classification]||'#9aa4ac'):ramp(p.normalized_factors[layer])
  return {color:chosen?'#123f56':basemap==='satellite'?'#f5ffff':'#fff',weight:chosen?3:1.1,
   opacity:.95,fillColor:fill,fillOpacity:basemap==='satellite'?(chosen?.55:.32):(chosen?.9:.73)}
 }
 const onEachFeature=(feature,leafletLayer)=>{
  const p=feature.properties
  leafletLayer.on({
   click(e){L.DomEvent.stopPropagation(e);onSelect(p.id)},
   mouseover(){leafletLayer.setStyle({weight:3,fillOpacity:basemap==='satellite'?.6:.86})},
   mouseout(){leafletLayer.setStyle(style(feature))}
  })
  const factorCount=(p.available_factors||[]).length
  const best=(p.top_drivers||[])[0]
  leafletLayer.bindTooltip(`<b>${safe(p.name||p.id)}</b><br/>${safe(p.classification)} | ${p.suitability_score==null?'No score':Math.round(p.suitability_score*100)+'/100'}<br/>${factorCount}/5 factors${best?` · Strongest: ${safe(best)}`:''}`,{sticky:true,direction:'top',className:'cell-tooltip'})
 }
 return <div className="map-shell">
  <MapContainer center={[17.41,78.475]} zoom={11} className="leaflet-map" scrollWheelZoom={true} zoomControl={true}>
   {basemap==='streets'?
    <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>:
    <TileLayer attribution='Imagery &copy; <a href="https://www.esri.com/">Esri</a>, Maxar, Earthstar Geographics and GIS User Community' url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}" maxZoom={19}/>}
   <GeoJSON key={key} data={geo} style={style} onEachFeature={onEachFeature}/>
   <ScaleControl position="bottomleft"/><ClickAnywhere onMapClick={onMapClick}/>
   <FlyTo selected={selected} jumpTo={jumpTo} searchPoint={searchPoint}/><ResetViewport resetVersion={resetVersion}/>
   {selected?.centroid&&<CircleMarker center={[selected.centroid[1],selected.centroid[0]]} radius={5} pathOptions={{color:'#173c57',fillColor:'#fff',fillOpacity:1,weight:2}}><Tooltip direction="top">Scoring cell reference: {selected.name}</Tooltip></CircleMarker>}
   {searchPoint&&<Marker position={[searchPoint.lat,searchPoint.lon]} icon={searchPoint.kind==='device-location'?devicePin:searchPin}><Tooltip direction="top" permanent={false}>{searchPoint.kind==='device-location'?'Your approximate location':'Searched place'}: {searchPoint.name}</Tooltip></Marker>}
  </MapContainer>
  <div className="map-controls" role="group" aria-label="Map options">
   <div className="map-control-box"><label htmlFor="base-map-type">BASE MAP</label><select id="base-map-type" value={basemap} onChange={e=>setBasemap(e.target.value)}><option value="streets">Street map</option><option value="satellite">Satellite imagery</option></select></div>
   {features.length>0&&<div className="map-control-box"><label htmlFor="map-layer">SCORE LAYER</label><select id="map-layer" value={layer} onChange={e=>setLayer(e.target.value)}><option value="suitability">Recharge score</option>{Object.entries(factorLabels).filter(([k])=>data?.metadata?.active_factors?.includes(k)).map(([k,v])=><option key={k} value={k}>{v} map</option>)}</select></div>}
   <button type="button" className="map-reset-btn" onClick={onReset} title="Reset map to the full Hyderabad study area"><RotateCcw size={14}/> Reset map</button>
  </div>
  {features.length>0&&<div className={`map-legend ${legendOpen?'':'collapsed'}`}>
   <button type="button" className="legend-toggle" aria-expanded={legendOpen} onClick={()=>setLegendOpen(v=>!v)}><Crosshair size={14}/> {layer==='suitability'?'Water score':`${factorLabels[layer]} map`} {legendOpen?<ChevronDown size={14}/>:<ChevronUp size={14}/>}</button>
   {legendOpen&&<div className="legend-items">{(layer==='suitability'?Object.entries(palette):[['0.75–1.00','#16866c'],['0.55–0.74','#5cb4a0'],['0.35–0.54','#e6ac4b'],['0–0.34','#e5746b'],['Excluded','#9aa4ac']]).map(([name,color])=><span key={name}><i style={{background:color}}/>{name}</span>)}</div>}
   {legendOpen&&<div className="legend-note"><span className="dot-legend">●</span> Grid-cell centre <span>📍 Searched point</span></div>}
  </div>}
 </div>
}
