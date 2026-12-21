import {test} from 'node:test'
import assert from 'node:assert/strict'
import {getScenarioInsights} from '../frontend/src/scenarioInsights.js'

const cell = (id,score,cls='Moderate',factors={rainfall:.2,soil:.1,slope:.1,landcover:.1,geology:.05}) => ({
 type:'Feature',properties:{id,suitability_score:score,classification:cls,contributions:factors,missing_factors:[]}
})
const collection = features => ({type:'FeatureCollection',features})
test('reports exact selected-cell point change and number of changed cells',()=>{
 const before=collection([cell('a',.66),cell('b',.5)])
 const after=collection([cell('a',.62,'Moderate',{rainfall:.16,soil:.1,slope:.1,landcover:.1,geology:.05}),cell('b',.5)])
 const result=getScenarioInsights(before,after,'a')
 assert.equal(result.deltaPoints,-4)
 assert.equal(result.affected,1)
 assert.equal(result.classesChanged,0)
 assert.equal(result.biggestFactor.key,'rainfall')
 assert.match(result.insights[0],/decreases by 4.00 points/)
})
test('notifies when screening classification changes',()=>{
 const result=getScenarioInsights(collection([cell('x',.70,'High')]),collection([cell('x',.67,'Moderate')]),'x')
 assert.equal(result.classesChanged,1)
 assert.match(result.insights[1],/changes from High to Moderate/)
})
test('reports missing selection or comparison safely',()=>{
 assert.equal(getScenarioInsights(null,null,'missing').deltaPoints,null)
})
