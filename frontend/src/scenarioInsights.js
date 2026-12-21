/** Explainable sensitivity summaries. Values are index points, not water volume or predictions. */
export const factorLabels = {
  rainfall: 'Rainfall', soil: 'Soil', slope: 'Slope',
  landcover: 'Land cover', geology: 'Rock / recharge condition'
}

const score = (feature) => feature?.properties?.suitability_score
const byId = (collection) => new Map((collection?.features || []).map(f => [f.properties.id, f.properties]))
const points = value => Number.isFinite(value) ? Number((value * 100).toFixed(2)) : null

export function getScenarioInsights(baseline, scenario, selectedId) {
  const previous = byId(baseline)
  const current = byId(scenario)
  const before = previous.get(selectedId)
  const after = current.get(selectedId)
  let affected = 0
  let classesChanged = 0
  for (const [id, p] of previous) {
    const q = current.get(id)
    if (!q) continue
    if (p.classification !== q.classification) classesChanged++
    if (score({properties:p}) != null && score({properties:q}) != null &&
        Math.abs(q.suitability_score - p.suitability_score) >= .005) affected++
  }
  if (!before || !after) return {
    before, after, deltaPoints: null, affected, classesChanged,
    insights: ['Choose a mapped scoring cell to review its sensitivity to the selected assumptions.']
  }
  const deltaPoints = before.suitability_score != null && after.suitability_score != null
    ? points(after.suitability_score - before.suitability_score) : null
  const contributions = Object.keys(factorLabels).map(k => ({
    key:k,
    value: before.contributions?.[k] != null && after.contributions?.[k] != null
      ? points(after.contributions[k] - before.contributions[k]) : null
  })).filter(v => v.value != null).sort((a,b) => Math.abs(b.value) - Math.abs(a.value))
  const biggest = contributions.find(c => Math.abs(c.value) >= .005)
  const insights = []
  if (deltaPoints === null) {
    insights.push('This cell has insufficient comparable factors for a before-and-after numeric score.')
  } else if (Math.abs(deltaPoints) < .01) {
    insights.push('The selected assumptions do not meaningfully change this cell’s current suitability index.')
  } else {
    insights.push(`The index ${deltaPoints < 0 ? 'decreases' : 'increases'} by ${Math.abs(deltaPoints).toFixed(2)} points under these assumptions${biggest ? `; the largest contribution change is ${factorLabels[biggest.key]} (${biggest.value > 0 ? '+' : ''}${biggest.value.toFixed(2)} points)` : ''}.`)
  }
  if (before.classification !== after.classification) {
    insights.push(`The screening classification changes from ${before.classification} to ${after.classification}; this is not a construction approval.`)
  } else if (before.classification === 'Excluded') {
    insights.push('This cell remains excluded by existing land-cover screening constraints, even when its numeric index changes.')
  } else {
    insights.push(`The cell remains classified as ${after.classification}; a change in score does not automatically mean a change in suitability class.`)
  }
  const missing = after.missing_factors || []
  if (missing.length) insights.push(`Some factors are unavailable (${missing.map(x => factorLabels[x] || x).join(', ')}); interpret comparisons cautiously.`)
  else insights.push('All five factor ratings are present for this cell, but their units, weights and field relevance still need validation.')
  return {before, after, deltaPoints, affected, classesChanged, biggestFactor:biggest, insights}
}
