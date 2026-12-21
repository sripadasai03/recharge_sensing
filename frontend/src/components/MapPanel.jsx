import React, {useMemo, useEffect} from 'react'
import {MapContainer, TileLayer, GeoJSON, Marker, ScaleControl, useMap, useMapEvents} from 'react-leaflet'
import {Layers2, Crosshair} from 'lucide-react'
import L from 'leaflet'

const palette = {High:'#238e73', Moderate:'#e6ab4a', Low:'#e4756a', Excluded:'#9aa4ac'}
export const factorLabels={rainfall:'Rainfall',soil:'Soil',slope:'Slope',landcover:'Land cover',geology:'Rock type'}

function ramp(v) {
  if(v===null||v===undefined)return '#9aa4ac'
  if(v >= .75) return '#16866c'
  if(v >= .55) return '#5cb4a0'
  if(v >= .35) return '#e6ac4b'
  return '#e5746b'
}
const pin=L.divIcon({className:'point-pin',html:'<span>📍</span>',iconSize:[27,34],iconAnchor:[14,29]})
function CoverageView({statewide}){
 const map=useMap()
 useEffect(()=>{
  if(statewide) map.setView([17.8,79.25],7)
 },[statewide,map])
 return null
}
function ClickAnywhere({onMapClick}){useMapEvents({click(e){onMapClick?.(e.latlng.lat,e.latlng.lng)}});return null}
function FlyTo({selected, searchPoint, jumpTo}){
 const map=useMap()
 useEffect(()=>{map.invalidateSize();if(jumpTo && searchPoint && Number.isFinite(searchPoint.lat) && Number.isFinite(searchPoint.lon)){map.flyTo([searchPoint.lat,searchPoint.lon],13,{duration:.6})}
 else if(selected && jumpTo){const [lon,lat]=selected.centroid; map.flyTo([lat,lon],13,{duration:.55})}},[map,jumpTo,selected?.id,searchPoint?.lat,searchPoint?.lon])
 return null
}
export default function MapPanel({data,selectedId,onSelect,layer,setLayer,jumpTo,searchPoint,onMapClick}){
  const features=data?.features || []
  const selected=features.find(f=>f.properties.id===selectedId)?.properties
  const key=`${selectedId}-${layer}-${data?.metadata?.rainfall_change_percent}-${data?.metadata?.urbanization_change_percent}-${Object.values(data?.metadata?.weights||{}).join('-')}`
  const geo=useMemo(()=>({type:'FeatureCollection',features}),[features])
  const style=(feature)=>{
    const p=feature.properties
    const chosen = p.id===selectedId
    const fill = p.classification==='Excluded'?palette.Excluded:layer==='suitability'?(palette[p.classification] || '#9aa4ac'):ramp(p.normalized_factors[layer])
    return {color:chosen?'#0c2830':'#fff',weight:chosen?3:1.1,opacity:.9,fillColor:fill,fillOpacity:chosen?.9:.73}
  }
  const onEachFeature=(feature,leafletLayer)=>{
    const p=feature.properties
    leafletLayer.on('click',(e)=>{L.DomEvent.stopPropagation(e);onSelect(p.id)})
    leafletLayer.bindTooltip(`${p.name||p.id} · ${p.classification} · ${p.suitability_score==null?'—':Math.round(p.suitability_score*100)}/100`,{sticky:true})
  }
  return <div className="map-shell">
    <MapContainer center={data?.metadata?.source_metadata?.geography_scope==='statewide'?[17.85,79.2]:[17.369,78.481]} zoom={data?.metadata?.source_metadata?.geography_scope==='statewide'?7:12} className="leaflet-map" scrollWheelZoom={true} zoomControl={true}>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <GeoJSON key={key} data={geo} style={style} onEachFeature={onEachFeature}/>
      <CoverageView statewide={data?.metadata?.source_metadata?.geography_scope==='statewide'}/><ScaleControl position="bottomleft"/><ClickAnywhere onMapClick={onMapClick}/><FlyTo selected={selected} jumpTo={jumpTo} searchPoint={searchPoint}/>{searchPoint&&<Marker position={[searchPoint.lat,searchPoint.lon]} icon={pin}/>}
    </MapContainer>
    <div className="map-top-left"><div className="floating-pill"><Layers2 size={14}/> Hyderabad map</div></div>
    {features.length>0&&<div className="map-top-right"><div className="map-layer-box"><label htmlFor="map-layer">MAP LAYER</label><select id="map-layer" value={layer} onChange={e=>setLayer(e.target.value)}><option value="suitability">Recharge score</option>{Object.entries(factorLabels).filter(([key])=>data?.metadata?.active_factors?.includes(key)).map(([key,val])=><option key={key} value={key}>{val} map</option>)}</select></div></div>}
    {features.length>0&&<div className="map-legend"><div className="legend-header"><Crosshair size={13}/> {layer==='suitability'?'Water score':`${factorLabels[layer]} map`}</div>{layer==='suitability'?Object.entries(palette).map(([name,color])=><span key={name}><i style={{background:color}}/>{name}</span>):[['0.75–1.00','#16866c'],['0.55–0.74','#5cb4a0'],['0.35–0.54','#e6ac4b'],['0–0.34','#e5746b'],['Excluded','#9aa4ac']].map(([name,color])=><span key={name}><i style={{background:color}}/>{name}</span>)}</div>}
  </div>
}
