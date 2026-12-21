# ReChargeSense – Advanced Simulator and Current Location Update

This is a **complete replacement project folder**, built on the previous Enhanced Website ZIP. It preserves the three pages (Home, Water scoring, For future), Team RenewCrew branding, satellite/streets base maps, locality search, CSV and PDF exports, and the existing 90-cell Hyderabad dataset.

## What's new

### For Future – Advanced simulator

- Two **side-by-side maps** show the baseline and changed suitability indexes for the **same scoring cells**.
- Maps are synchronized: pan/zoom one and the other follows. Click a cell on either map to compare that cell.
- Switch the comparison maps between **Street map** and **Satellite imagery**.
- View the score map or individual factor maps (rainfall, soil, slope, land cover, geology, when present).
- Try quick scenario presets: **20% less rainfall**, **more built-up land**, or **combined changes**; use the existing sliders for precise changes.
- Side-by-side scores, contribution differences, and automatic **planning insights** now appear with counts of changed cells and changes to screening classes.
- The For Future PDF export now uses the area chosen for comparison, rather than an unrelated selection on Water scoring.

Scenarios are **sensitivity tests of a preliminary weighted index**, not forecasts of physical groundwater changes or engineering recommendations. Changing built-up assumptions adjusts the land-cover rating but does not rewrite the underlying land-cover map or construct a real future land-use dataset. Excluded cells remain excluded based on existing mapping constraints.

### Water Scoring – Use my location

- New **Use my location** button next to the search box.
- Browser asks the visitor for explicit location permission on click; the site does not request location automatically.
- When permitted, it shows a **distinct blue device marker**, centres the map, and finds the scoring cell that contains those coordinates.
- Approximate device accuracy is shown. A score represents the surrounding mapped cell, **not the exact phone/GPS spot**.
- If outside the processed Hyderabad study area, the visitor sees the location marker and an explanatory message, **not a made-up score**.
- On denial, timeout, missing geolocation support or insecure HTTP, helpful messages guide the visitor back to map selection or manual coordinates.
- The location may be sent to the ReChargeSense backend to retrieve nearby groundwater well records. Users should only share location if they consent.

### HTTPS requirement

The browser's Geolocation API works on a **secure HTTPS site** (e.g. Render) or on `http://localhost` for development, subject to the visitor's browser/device settings and permissions. Location accuracy varies across devices.

## Update GitHub and Render – without deleting services

1. Download and extract `ReChargeSense_Advanced_Simulator_Location.zip`.
2. Open GitHub Desktop and choose the existing `recharge_sensing` repository.
3. Select **Repository → Show in Explorer** to open its local GitHub folder.
4. Open the extracted `recharge_sensing` folder. Copy **the contents** (frontend, backend, data, geospatial, tests and files) into your existing repository folder, replacing matching files. Do **not** delete or replace the hidden `.git` folder.
5. In GitHub Desktop, verify there are modified frontend files (including `App.jsx`, `PlaceSearch.jsx`, `MapPanel.jsx`, the new `ScenarioCompareMaps.jsx` and `scenarioInsights.js`) and this guide.
6. Commit with the message `Add advanced simulator and current location` and select **Push origin**.
7. In Render, check both existing services: the Python backend (`recharge_sensing-api`) and the frontend Static Site (inside **My project**). Redeploy the latest commit if automatic deployment did not occur. **Do not create new services.**
8. In the Static Site environment, ensure `VITE_API_URL` is still set to the actual deployed backend URL (without an ending slash) and redeploy after changing the variable.
9. After Render reports **Live**, hard-refresh the site (Ctrl + Shift + R) to clear cached JavaScript.

## How to test

1. **Water scoring:** Search for Shaikpet or Khairatabad; verify the map marker and grid cell agree.
2. **Use my location:** Click the button. Grant browser permission, confirm it shows a blue marker and a corresponding grid cell if inside the pilot. Deny access and verify the error text is understandable.
3. **For future:** Open the page, select a map cell, and click **20% less rain**. Two maps should display baseline and scenario with the same centre/zoom. Compare score cards, factor changes, number of changed cells and planning insights.
4. Pan/zoom either comparison map. The other map should follow; try satellite and a factor map.
5. Use a different comparison area, then export PDF. The generated report should describe **that area**.
6. Check mobile display – the two maps should stack vertically and remain synchronized.

## Tests

Backend test suite: `python -m unittest discover -s tests -v` (from the project root).

Simulator insights test suite: `node --test tests/test_scenario_insights.mjs`.

Frontend build (requires installed dependencies):

```bash
cd frontend
npm ci
npm run build
```

## Limitations

- Current geospatial inputs and weights remain the **existing preliminary Hyderabad screening dataset**; this update does not add real forecast data or validate aquifer recharge conditions.
- The known soil-unit issue in geospatial preprocessing should be investigated and corrected in a separately verified data refresh before presenting scores as scientifically validated.
- Public online maps and geocoding require an internet connection. A visitor's browser may block location sharing even on HTTPS.
