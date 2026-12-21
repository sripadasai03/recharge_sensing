# ReChargeSense — update the existing Render website

You do **not** need to delete either Render service.

## What was repaired (previous update)

- Fixed the reported Shaikpet mismatch: a well in the uploaded CSV was labelled `Shaikpet` but positioned at `17.5919, 79.2738`, far from Shaikpet in Hyderabad. The app now uses the mapped OpenStreetMap locality point (`17.4058, 78.40065`) for that search.
- Added carefully sourced offline map-location lookups for a few other Hyderabad neighbourhoods: Gachibowli, Golconda, Miyapur, and Jubilee Hills.
- Public place search no longer silently substitutes monitoring-well coordinates when online geocoding fails. Other neighbourhood names can use Photon and bounded Nominatim/OpenStreetMap search, with offline grid/coordinate search when needed.
- Updated the missing-score message to distinguish a location **outside** the scored pilot map from a missing deployed scoring file.
- Changed the nearest-well list to exclude stations labelled as distant Telangana districts when the user is searching inside the Hyderabad pilot; some uploaded well locations are mismatched.
- Flagged zero-depth well observations for source verification instead of presenting them as assured depth readings.
- Added `scored_area_count` to `/api/health` and improved mobile map layout.

## Steps on Windows using GitHub Desktop

1. Extract this ZIP.
2. Open your existing local GitHub folder named `recharge_sensing` (the one already used by GitHub Desktop).
3. Copy the **contents** of this extracted folder into that existing repository folder, replacing matching files. Keep its hidden `.git` directory untouched. Do **not** copy `.git` or `node_modules` from any old ZIP.
4. Open GitHub Desktop. Confirm the changed files under **Changes**; enter `Fix Hyderabad place search and scoring display`; click **Commit to main**, then **Push origin**.
5. Open Render and keep your existing backend `recharge_sensing-api` and frontend Static Site. They should redeploy from GitHub if automatic deployment is on; if not, use each service's **Manual Deploy → Deploy latest commit**.
6. Confirm your Static Site has the `VITE_API_URL` environment variable pointing to the **actual backend HTTPS URL**, and rebuild/redeploy it if changed.
7. Test `[your-backend-URL]/api/health`. Expected `scored_area_count: 90` and `data_mode: HYDERABAD_SCREENING`.
8. Open your public website in a fresh browser tab and search `Shaikpet`. Select the mapped Shaikpet locality. The map should centre around `17.4058, 78.40065` and display its preliminary scoring-grid score (approximately **52/100** using the supplied data and default weights).

## Important notes

- `data/real_sites.geojson` and `data/observations.sqlite` are included and must be committed to the repository. There are **90 processed scoring cells** in the GeoJSON. Do not run a map-data download during every Render startup.
- Raw GeoTIFF input files are included in the complete ZIP for local reproduction but excluded by `.gitignore`. Render uses the precomputed GeoJSON and SQLite file for the public website.
- The groundwater source CSV contains many suspect geographic coordinates and some zero-level readings. This fix prevents some misleading location selections, **but does not repair or independently verify the raw monitoring measurements**. Do not interpret proximity to a purported monitoring well as confirmed accuracy.
- The preliminary score is a coarse screening index for a cell, not a precise street-level site assessment or an engineering recommendation.
- The updated backend was tested locally with FastAPI endpoint checks. A full frontend Vite build could not be completed in this environment because npm packages could not be downloaded, so verify the Render frontend build logs after pushing.


**New features:** For the latest place-search, map controls, satellite view, scenario comparison and PDF exports, follow `FEATURE_UPGRADE_GUIDE.md`.
