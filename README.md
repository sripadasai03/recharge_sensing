# recharge_sensing
ReChargeSense is a web-based groundwater recharge planning system that uses geographical data to identify suitable recharge areas in Hyderabad, visualize groundwater records, and explore changes in environmental conditions.
# ReChargeSense

### An Explainable GeoAI-Based Groundwater Recharge Planning and Decision Support System

**Team:** RenewCrew

**Hackathon:** GNITS – NRSC Hackathon 2026

**Domain:** Geospatial Technology, Remote Sensing and Sustainable Water Resource Management

## About the Project

Groundwater is an important source of water for households, farming and industries. Due to increasing water usage, urban development and changes in rainfall, many areas face groundwater shortages.

ReChargeSense is a web application developed to help identify areas that may be suitable for groundwater recharge.

The project uses geographical and environmental data, including rainfall, soil, land cover and terrain slope, to calculate preliminary suitability scores.

It also displays groundwater monitoring records and allows users to explore how changes in environmental conditions may affect the results.

The initial study area focuses on selected parts of Hyderabad, Telangana.

## Features

**1. Home**

- Introduction to ReChargeSense
- Information about groundwater recharge
- Project uses and benefits
- Overview of data sources

**2. Water Scoring**

- Search for places in Hyderabad
- View locations on an interactive map
- Check available groundwater recharge suitability scores
- Understand the factors affecting each score
- View nearby groundwater monitoring wells
- Explore previous groundwater-level readings
- View areas with higher preliminary suitability

**3. For Future**

- Explore changes in rainfall
- Simulate changes in land use
- Adjust scoring factor weights
- Observe how different conditions affect suitability scores

## Data Sources

The project uses publicly available geographical datasets and groundwater monitoring records.

| Data | Source | Purpose |
|---|---|---|
| Rainfall | ERA5-Land / Open-Meteo | Historical rainfall information |
| Land cover | ESA WorldCover | Identifying built-up, agricultural and vegetated areas |
| Elevation | NASADEM / SRTM | Calculating terrain slope |
| Soil | ISRIC SoilGrids | Sand and clay properties, when available |
| Groundwater levels | Telangana monitoring-well records | Historical water-level observations |
| Rainfall records | IMD | State-level rainfall reference |
| Map and place search | OpenStreetMap | Map display and location search |

Geological data will be added when suitable rock-type and aquifer information is available.

## How It Works

1. The user searches for a place or selects an area on the map.
2. The system identifies the available environmental information.
3. Each available factor is given a suitability rating.
4. The ratings are combined using a weighted scoring method.
5. The application displays the preliminary suitability score and its contributing factors.
6. Nearby groundwater monitoring records are displayed where available.
7. Users can test how changes in environmental conditions affect the results.

The scoring model currently uses the environmental factors successfully processed for the selected area. Missing factors are not assigned artificial values.

## Technologies Used

**Frontend**
- React.js
- JavaScript
- HTML and CSS
- Leaflet

**Backend**
- Python
- FastAPI

**Data Processing**
- NumPy
- Pandas
- GeoPandas
- Rasterio
- Geospatial data analysis

**Tools**
- Visual Studio Code
- GitHub
- OpenStreetMap

## Project Structure

```text
ReChargeSense/
│
├── frontend/
│   └── Website files
│
├── backend/
│   └── API and scoring logic
│
├── geospatial/
│   └── Map processing and data scripts
│
├── data/
│   └── Groundwater records and map data
│
├── requirements.txt
├── run_local.bat
└── README.md
```

## How to Run the Project

### Requirements

- Python
- Node.js and npm
- Internet connection for downloading geographical data and online maps

### Step 1: Download the Project

Clone the repository or download it as a ZIP file and extract it.

### Step 2: Install, prepare data and start

Run `run_local.bat`. Choose option 1 to install Python and website dependencies, option 2 to prepare or refresh map data, and option 3 to start the backend and website. The data preparation step requires internet access; some sources may be temporarily unavailable.

Open the website in your browser:

`http://localhost:5173`

The backend API runs at:

`http://127.0.0.1:8000`

## Current Project Status

The project currently includes the website, place search, groundwater monitoring records, environmental scoring, and scenario analysis.

Rainfall, slope and land-cover layers have been used in the current prototype. Soil and geological information require further integration where suitable datasets are available.

The generated suitability scores are preliminary estimates based on available geographical information. Further geological assessment and validation are required before selecting actual groundwater recharge construction sites.

## Future Improvements

- Integrate complete soil and geological datasets
- Improve groundwater recharge suitability assessment
- Expand the study area
- Improve site-ranking accuracy
- Validate results using groundwater observations and regional studies
- Generate detailed groundwater assessment reports

## Team

**RenewCrew**

Developed for the **GNITS – NRSC Hackathon 2026**.

G. Narayanamma Institute of Technology and Science (for Women), Hyderabad.


## Public Render deployment and map checks

Keep your two existing Render services. Do not delete and recreate them for a
missing score or inaccurate location. Push updated code through GitHub.

- **Python Web Service:** repository root blank; build: `pip install -r requirements.txt`;
  start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
- **React Static Site:** root directory `frontend`; build: `npm install && npm run build`;
  publish `dist`. Set `VITE_API_URL` to the actual Python Web Service HTTPS URL.
  After changing Vite environment variables, redeploy the Static Site.
- `data/real_sites.geojson` **must be committed to GitHub**. It contains the
  precomputed Hyderabad suitability map (90 cells in this project). Raw `.tif`
  downloads are excluded from Git by `.gitignore`, which is intentional.
- Visit `[your-backend-url]/api/health` and verify `scored_area_count` is **90**
  and `data_mode` is `HYDERABAD_SCREENING`. `/api/analyze` is a POST endpoint.
- Search `Shaikpet`: the locality should now resolve to approximately
  `17.4058, 78.40065`, not the uploaded well record `17.5919, 79.2738`.
  A few additional Hyderabad neighborhoods have audited OpenStreetMap
  representative points (Gachibowli, Golconda, Miyapur, Jubilee Hills).
  Other place names use the online Photon service. If the online geocoder is
  unavailable, the app no longer substitutes an unverified well position.
- The supplied groundwater well CSV contains questionable coordinates and
  zero readings. Historical observations are preserved, but map searches avoid
  using out-of-coverage well coordinates as locality positions. The remaining
  well coordinates and zero measurements require independent verification.
- Location accuracy for other place names still depends on the external Photon
  geocoding service. It can be slow or rate-limited.

**Important:** Environmental suitability scores remain provisional screening
indices. This update corrects map selection and reporting, not ground-truth
validation of the geospatial datasets or groundwater measurements.

## December 2026 usability update

See **`FEATURE_UPGRADE_GUIDE.md`** for full instructions on the improved place search, satellite/streets map switch, Reset map, hover information, expandable legend, For Future baseline/scenario comparison and PDF report downloads. Both the existing React frontend and FastAPI backend need to be redeployed from the same GitHub commit. Preliminary suitability scores remain subject to scientific validation.

## ReChargeSense 3.0 – Tools & Research Workspace

The latest interface adds a fourth **Tools & Research** workspace:

- **Groundwater assistant:** answers from the selected area's project context. It supports Google Gemini (`GEMINI_API_KEY`, preferred when present) or OpenAI (`OPENAI_API_KEY`). Without either key or when the provider quota is exhausted, it returns a clearly labelled guided fallback.
- **Assistant language:** English and Telugu can be selected inside the AI assistant only. The rest of the website navigation and pages remain in English. The assistant includes microphone input and read-aloud controls using browser Web Speech features where supported.
- **Structure recommender:** preliminary rule-based screening using available slope/geology attributes. It always requires field checks; no pollution-safety layer is currently available.
- **Rooftop calculator:** estimates annual runoff and design-storm runoff volume with `roof area × rainfall × runoff coefficient`. Tanker equivalence assumes 5,000 L. Storage footprint and cost are editable planning assumptions, not construction designs or quotations.
- **Data reliability indicator:** a transparent 0–100 completeness/proximity indicator based on factor coverage, distance to the nearest imported monitoring well, and age of its latest record. It is not statistical confidence or prediction accuracy.
- **Hard-rock geology panel:** displays the current TGRAC rock/aquifer attributes where present. Fracture lineaments and weathered-zone thickness are explicitly marked unavailable until sourced and processed.
- **Priority shortlist:** a preliminary screening order based on suitability and available built-up fraction. It is not a validated groundwater-stress map.
- **Community reports:** residents can submit observations and an optional photo. Records are stored in a separate `community_reports` table with `pending_verification` status and are never mixed into official observations or suitability scores.
- **Seasonal validation explorer:** compares within-year June–August and October–December monitoring-well averages for paired years in the Hyderabad pilot bounding area. It is descriptive only and does not prove recharge causation.

### New API endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/assistant` | POST | Context-aware assistant; uses Gemini first when `GEMINI_API_KEY` is configured, otherwise OpenAI, then guided fallback |
| `/api/community/reports` | POST | Save an unverified community observation and optional image |
| `/api/innovation/validation` | GET | Return seasonal paired groundwater observation summaries |

### Render configuration for the assistant

For a free-tier option, create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey), then add `GEMINI_API_KEY` as a secret environment variable on the existing **backend Web Service** in Render. The backend uses Gemini first when this key is present. `GEMINI_MODEL` is optional and defaults to `gemini-3.8-flash`. Free-tier model access and quotas vary by account and model; check Google AI Studio's Rate limits page. Free-tier data may be used by Google to improve its products, so do not send personal or sensitive information. If you prefer OpenAI, set `OPENAI_API_KEY` instead; API billing is separate from a ChatGPT subscription. Never put either key in frontend variables, source code, README examples, or GitHub.

The AI assistant's English/Telugu selector is inside the assistant card only. The rest of the website remains English. Microphone input uses browser speech recognition (support varies by browser); spoken answers use the device/browser's available speech synthesis voice. Telugu speech quality and availability depend on installed browser/device voices.

### Important research limitations

The structure suggestions, rooftop sizing proxy, priority ordering and reliability indicator are early-stage decision-support aids. Pollution proximity, detailed fracture lineaments and weathered-zone thickness are not present in the current dataset. Community submissions remain unverified. The seasonal validation explorer is not causal model validation. Construction decisions require site-specific hydrogeological, water-quality and engineering assessment.

## AI Assistant setup and voice support

Set `GEMINI_API_KEY` on the Render backend for the Gemini free tier where available, or use `OPENAI_API_KEY` for OpenAI API access. Gemini is attempted first if both are set. To use a different Gemini model, set `GEMINI_MODEL`; the default is `gemini-3.8-flash`. Provider quotas can still cause HTTP 429 responses. Check the provider dashboard for the exact quota/billing cause; a ChatGPT subscription does not include OpenAI API credits.

The assistant alone offers English/Telugu selection. Its microphone uses browser speech recognition and its speaker control uses browser/device text-to-speech. Recognition is not supported in every browser and Telugu voices vary by device. The rest of the website stays in English.
