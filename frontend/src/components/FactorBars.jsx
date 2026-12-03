import React from 'react'
import {factorLabels} from './MapPanel.jsx'

const allFactors = ['rainfall','soil','slope','landcover','geology']
const missingHelp = {
  soil: 'Requires a soil map (sand and clay data)',
  geology: 'Needs TGRAC rock and recharge-condition information',
  rainfall: 'Requires regional rainfall data',
  slope: 'Requires an elevation map',
  landcover: 'Requires a land-cover map'
}

export default function FactorBars({site}) {
  if (!site) return <p className="muted">Choose a place to see the factors.</p>
  const factors = site.normalized_factors || {}
  const count = allFactors.filter(k => factors[k] != null).length
  return <div className="factors-list">
    <p className="factor-count">Using {count} of 5 factors</p>
    {site.observed?.rock_type && <p className="factor-count">Rock type: {site.observed.rock_type}{site.observed.recharge_conditions ? ` · Recharge conditions: ${site.observed.recharge_conditions}` : ''}</p>}
    {site.observed?.soil_sand_pct_0_5cm != null && <p className="factor-count">Surface soil: {site.observed.soil_sand_pct_0_5cm}% sand, {site.observed.soil_clay_pct_0_5cm}% clay</p>}
    {allFactors.map(k => {
      const rating = factors[k]
      const available = rating != null
      const contribution = site.contributions?.[k]
      const weight = site.effective_weights?.[k]
      return <div className={`factor-row ${available ? '' : 'factor-missing'}`} key={k}>
        <div className="factor-label">
          <span>{factorLabels[k]}</span>
          <strong>{available && contribution != null ? `${(contribution*100).toFixed(1)} pts` : 'Not available'}</strong>
        </div>
        {available ? <>
          <div className="factor-track"><div className="factor-fill" style={{width:`${Math.round(rating*100)}%`}}/></div>
          <div className="factor-sub">Rating {Math.round(rating*100)}/100 <span>Weight {weight == null ? '—' : `${Math.round(weight*100)}%`}</span></div>
        </> : <p className="factor-unavailable">{missingHelp[k]}</p>}
      </div>
    })}
  </div>
}
