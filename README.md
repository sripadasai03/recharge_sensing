# ReChargeSense 💧

### An Explainable Geospatial Groundwater Recharge Planning and Decision-Support System

**Team:** RenewCrew  
**Event:** GNITS–NRSC Hackathon 2026  
**Study area:** Hyderabad, Telangana, India  
**Live website:** https://recharge-sensing.onrender.com  
**Repository:** https://github.com/sripadasai03/recharge_sensing

## Overview

ReChargeSense is an interactive web application that helps users explore potential groundwater recharge suitability across a pilot area of Hyderabad. It combines environmental datasets, calculates a transparent preliminary suitability score for mapped areas, displays groundwater monitoring information, and lets users compare possible environmental scenarios.

The aim is to make geospatial information easier to understand and useful for early-stage water-resource planning. **The scores are preliminary screening indices—not measured recharge percentages, engineering approvals, or validated predictions of groundwater levels.**

## Features

### 1. Home
- Overview of groundwater recharge, the project, and its environmental data sources.
- Introduction to how the platform supports preliminary recharge planning.

### 2. Water Scoring
- Search Hyderabad localities, enter coordinates or grid references, or click on the map.
- Use **My Location** with browser permission to view the corresponding grid cell when inside the study area.
- Switch between **street** and **satellite** basemaps.
- Explore color-coded scoring cells, hover details, a map legend, a selected-location marker, and **Reset Map**.
- Inspect suitability ratings, contributing environmental factors, and available groundwater monitoring records.
- Review shortlisted candidate areas and export results as **CSV or PDF**.

### 3. For Future — Scenario Simulator
- Change rainfall assumptions, built-up/urbanization assumptions, and factor weights.
- Click **View Results** to jump to synchronized **Before vs After** maps on the same page.
- Compare baseline and modified scores, factor contributions, classification changes, and scenario insights.
- Explore how changes affect the *model's suitability index*; scenarios are not forecasts of future groundwater levels.

## How the Suitability Score Works

The application uses a **weighted overlay method**. Environmental inputs are converted to factor ratings between 0 and 1 and combined using:

\[
S = 100 \times \sum_i w_i r_i
\]

where `rᵢ` is a factor's normalized rating and `wᵢ` is its effective weight. When a factor is missing, the backend excludes it and renormalizes the weights of the available factors rather than inventing a value.

| Environmental factor | Default weight |
|---|---:|
| Rainfall | 22% |
| Soil properties | 27% |
| Terrain slope | 20% |
| Land use / land cover | 18% |
| Geology / recharge conditions | 13% |

The backend classifies eligible areas as **High** (70–100), **Moderate** (40–below 70), or **Low** (below 40). Separate land-cover constraints can mark an area **Excluded**. These weights, ratings, thresholds, and constraints are provisional research assumptions and require expert review and field validation.

**Example:** A displayed score of `66/100` is a relative suitability index. It does **not** mean 66% of rainfall becomes groundwater recharge.

## Environmental Data and Maps

| Layer | Source / role |
|---|---|
| Rainfall | Open-Meteo / ERA5-derived historical rainfall surfaces |
| Land cover | ESA WorldCover 2021 |
| Elevation and slope | SRTM elevation data |
| Soil texture | ISRIC SoilGrids sand and clay data |
| Geological conditions | TGRAC geological / recharge-condition reference data, where available |
| Groundwater observations | Telangana monitoring-well records stored separately from suitability scores |
| Rainfall reference records | IMD Telangana records stored separately from local scoring |
| Base map and location search | OpenStreetMap and public geocoding services; optional satellite basemap |

The included `data/real_sites.geojson` contains **90 processed scoring cells** for the current Hyderabad pilot. The original environmental products have different spatial resolutions; finer map display does not imply more precise measurements. Some place names depend on external geocoding services, and the current source observations include records requiring verification.

## Technology Stack

- **Frontend:** React, JavaScript, Vite, React Leaflet, Leaflet, CSS
- **Backend:** Python, FastAPI, Uvicorn
- **Geospatial processing:** Rasterio, NumPy, Shapely, PyProj
- **Data:** GeoJSON, GeoTIFF, SQLite, CSV
- **Reports:** ReportLab (PDF), CSV export
- **Hosting:** GitHub and Render (Static Site + Python Web Service)

## Project Structure

```text
recharge_sensing/
├── frontend/
│   ├── src/
│   │   ├── App.jsx                  # Three pages and main app logic
│   │   ├── scenarioInsights.js      # Before/after insight calculations
│   │   ├── styles.css
│   │   └── components/              # Maps, search, factor bars, observations
│   ├── package.json
│   └── package-lock.json
├── backend/
│   ├── main.py                      # FastAPI routes and API setup
│   ├── scoring.py                   # Weighted scoring and scenario analysis
│   ├── observations.py              # Place search and monitoring records
│   └── pdf_report.py                # PDF report generation
├── geospatial/                     # Data preparation and raster processing
├── data/
│   ├── real_sites.geojson           # Processed scoring cells
│   ├── observations.sqlite          # Groundwater and rainfall records
│   └── records/                     # Reference CSV files
├── tests/                           # Backend and scenario checks
├── requirements.txt                 # Python dependencies
├── .gitignore
└── README.md
```

## Run Locally

**Prerequisites:** Python and Node.js with npm.

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/sripadasai03/recharge_sensing.git
   cd recharge_sensing
   ```

2. Install Python dependencies and start the API (terminal 1):

   ```bash
   python -m pip install -r requirements.txt
   python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. Start the React development server (terminal 2):

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

4. Open `http://localhost:5173` and check the backend at `http://127.0.0.1:8000/api/health`.

The frontend defaults to `http://127.0.0.1:8000` when `VITE_API_URL` is not set. Preparing or regenerating environmental rasters is a separate process handled by the scripts in `geospatial/`; it is **not required for every normal website start** when processed data is present.

## Deploy on Render

The website uses **two existing Render services**, both connected to the same GitHub repository:

| Setting | Python backend — Web Service | React frontend — Static Site |
|---|---|---|
| Root directory | Repository root (blank) | `frontend` |
| Build command | `pip install -r requirements.txt` | `npm ci && npm run build` |
| Start / publish | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` | Publish directory: `dist` |

On the **frontend Static Site**, set `VITE_API_URL` to the **actual HTTPS URL of your deployed backend**. Then rebuild/redeploy the frontend so Vite includes the value. Ensure the backend CORS configuration allows the public frontend origin.

**Important:** Commit `data/real_sites.geojson` and `data/observations.sqlite` so the deployed backend can read the processed map and monitoring records. Raw raster files under `data/raw/` are excluded by `.gitignore` and are not required for serving the *already processed* scoring cells.

After deployment, open `[BACKEND_URL]/api/health`. For the bundled pilot dataset, `data_mode` should be `HYDERABAD_SCREENING` and `scored_area_count` should be `90`.

## API Overview

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/health` | GET | Service and dataset status |
| `/api/metadata` | GET | Factor and project metadata |
| `/api/coverage` | GET | Available source coverage and download status |
| `/api/analyze` | POST | Baseline or scenario suitability analysis |
| `/api/places/search` | GET | Search places or coordinates |
| `/api/places/suggestions` | GET | Search suggestions |
| `/api/groundwater/nearby` | GET | Nearby groundwater monitoring wells |
| `/api/report.csv` | POST | Download CSV results |
| `/api/report.pdf` | POST | Download PDF report |

## Limitations and Next Steps

ReChargeSense is a **pilot decision-support prototype**, not a certified recharge-site selection system. The scoring weights and factor transformations are heuristics; groundwater records may contain missing, zero, or questionable coordinates; public geocoding services may be unavailable; and the dataset requires independent scientific and field validation. In particular, soil raster units should be checked before regenerating ratings.

Planned improvements include expert-calibrated weights, stronger uncertainty reporting, field validation, finer spatial data where available, and expanded geographic coverage. Any proposed recharge construction still requires site-specific hydrogeological and engineering assessment.

## Team

**Team RenewCrew**  
G. Narayanamma Institute of Technology and Science (for Women), Hyderabad  
Developed for the **GNITS–NRSC Hackathon 2026**.
