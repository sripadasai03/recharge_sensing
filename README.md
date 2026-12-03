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
├── setup.bat
├── data.bat
├── start.bat
└── README.md
```

## How to Run the Project

### Requirements

- Python
- Node.js and npm
- Internet connection for downloading geographical data and online maps

### Step 1: Download the Project

Clone the repository or download it as a ZIP file and extract it.

### Step 2: Install Dependencies

Run:

`setup.bat`

This installs the required Python and React packages.

### Step 3: Prepare the Data

Run:

`data.bat`

This downloads available environmental data and prepares the groundwater suitability map.

The process requires internet access. Some sources may be temporarily unavailable.

### Step 4: Start the Application

Run:

`start.bat`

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
