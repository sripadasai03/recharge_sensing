# ReChargeSense – For Future: View Results navigation update

## What changed
- The **View results** button on the **For future** page no longer switches to **Water scoring**.
- It scrolls down within the same page to **Before & after on the map**, where the original and changed scenarios are shown side by side.
- Any rainfall, built-up area, or factor-weight adjustments already selected remain applied.
- If the maps are still loading, the target shows a loading message and then renders the comparison when the API responds.
- The existing three pages, features, dataset, and Team RenewCrew branding are preserved.

## Publish to the existing GitHub + Render site
1. Extract this ZIP and open the `recharge_sensing` folder inside it.
2. In GitHub Desktop select your existing `recharge_sensing` repository, then **Repository → Show in Explorer**.
3. Copy the **contents** of the extracted `recharge_sensing` folder into that existing repository directory, replacing same-named files. Keep its hidden `.git` directory untouched.
4. GitHub Desktop: **Commit to main** (for example, `Make View results jump to scenario comparison`) and **Push origin**.
5. Render: Open your existing React **Static Site** and confirm the latest commit deployed (or **Manual Deploy → Deploy latest commit**).
6. No backend redeploy is required for this navigation-only update if its deployed code matches the previous advanced-simulator ZIP.
7. Open the **For future** page, select a rainfall scenario, click **View results**, and confirm the page scrolls to the two comparison maps and displays that scenario. Repeat on mobile if possible.

## Technical changes
- `frontend/src/App.jsx`: uses a `useRef` scroll target; navigation button scrolls to the comparison section instead of changing pages.
- `frontend/src/styles.css`: gives the comparison target comfortable scroll positioning.
- All other functionality remains unchanged.

**Note:** Suitability calculations are a preliminary screening model, not scientifically validated forecasts.
