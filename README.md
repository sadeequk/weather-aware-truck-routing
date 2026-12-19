# LaneSafe — Weather-Aware Truck Routing

Full-stack assessment app that helps a truck driver compare three routes using weather at the truck’s estimated arrival time, load-weight limits, and travel time.

- **Frontend:** React + TypeScript + Leaflet
- **Backend:** Django JSON API
- **Routing / geocoding:** OSRM + Nominatim
- **Weather:** Open-Meteo hourly forecast (wind, rain, snow)

## What it does

1. Geocodes origin and destination.
2. Builds **3 route options**.
3. Samples weather every **10 / 25 / 50 miles** using ETA at each checkpoint.
4. Scores each checkpoint with the assessment wind / rain / snow bands and load rules.
5. Recommends a route by fewest no-travel miles, then severe miles, then high miles, then lowest average risk, then shortest time.
6. Draws routes, checkpoints, risk, and ETAs on a map.
7. Shows a corridor weather heatmap with a **0–48 hour** forecast slider. All 49 hourly frames arrive with the plan (one risk level per corridor point per hour), so the slider makes no network calls; it only recolours existing canvas circles.

The heatmap colours each corridor sample by its risk level on its own canvas pane; opacity and blur are applied to the pane as a whole. Overlapping samples blend into a soft band without changing colour, so an all-Low corridor stays green. (An additive heatmap such as leaflet.heat would turn dense Low areas orange or red.)

On the map, hover a route for its summary and click it to select it. Every route's checkpoints are drawn; the selected route's are larger.

Departure must be between 1 hour ago and 7 days ahead. The backend fetches as many forecast days as the longest route needs, and rejects any checkpoint whose ETA has no forecast hour within 90 minutes, instead of silently using the wrong hour.

## Risk rules

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind | < 25 mph | 25–34 | 35–44 | 45–54 | ≥ 55 mph |
| Rain | < 0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow | < 0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

Load overrides:

- ≥ 55 mph → No Travel for any load
- 45–54 mph and load > 30,000 lb → No Travel
- 35–44 mph and load > 40,000 lb → Severe

Checkpoint risk is the worst of wind (after load rules), rain, and snow.

Boundary choices (the spec's bands share endpoints, e.g. rain "0.10–0.25" and "0.25–0.50"):

- Wind uses the lower bound: 35.0 mph is High, 34.9 is Moderate.
- Rain and snow put a shared endpoint in the **lower** band: 0.25 in/hr rain is Moderate, 1.0 in/hr snow is Moderate. This matches "> 1.00" / "> 3.0" for No Travel.
- Weight limits are strict: exactly 30,000 lb or 40,000 lb does not trigger a load rule.
- Wind is sustained 10 m wind from Open-Meteo, not gusts (gusts are returned for display).

## Recommendation order

1. Fewest **No Travel** miles (treated as worse than Severe)
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest average risk
5. Shortest travel time

## Run locally

### Backend

```bash
cd weather-aware-truck-routing/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver 8000
```

### Frontend

```bash
cd weather-aware-truck-routing/frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The Vite dev server proxies `/api` to Django on port 8000.

Try **Chicago, IL → St. Louis, MO**, 42,000 lb, departing in about an hour.

## API

`POST /api/plan/`

```json
{
  "origin": "Chicago, IL",
  "destination": "St. Louis, MO",
  "departure": "2026-12-19T21:00:00.000Z",
  "load_weight": 42000,
  "sample_interval": 25
}
```

## Project layout

```
backend/planner/services/   routing, weather, risk, recommendation
frontend/src/               map UI, route cards, heatmap slider
```

## Notes

- Public OSRM often returns fewer than 3 alternatives. The backend then requests via-point corridors so the driver still sees 3 options.
- Open-Meteo hourly values are matched to each checkpoint ETA.
- Forecast lookups snap to a 0.1° grid (~7 mi, finer than the underlying weather models), so overlapping routes and nearby checkpoints share one forecast. Via-route and weather requests run in parallel, and timeouts retry once. A typical plan returns in ~6–7 s, almost all of it waiting on the public APIs.
- No API keys are required for local use.
- Basemap is Esri Light Gray (keyless, fast, muted under the risk colours). The public OSM tile server throttled bursts of tile requests to ~5 s per tile.
- The heatmap slider starts at the current hour; it opens at the departure hour, and "Jump to departure" returns there.

## Deploy

### Vercel (one project: React + Django API)

`vercel.json` builds the React app from `frontend/` and serves the Django API as a
Python serverless function (`api/index.py`) at `/api/*`. Frontend and API share one
origin, so no CORS or API URL setup is needed.

1. In Vercel choose **Add New → Project**, import this GitHub repo, keep the root directory as `/`.
2. Deploy. No environment variables are required (`DJANGO_DEBUG=false` and
   `.vercel.app` hosts are the function's defaults).

The root `requirements.txt` mirrors `backend/requirements.txt` because Vercel installs
Python dependencies from the project root.

### Render (alternative)

`render.yaml` defines the Django API (gunicorn) and the static React build as two services.
After the first deploy, set `DJANGO_ALLOWED_HOSTS` / `CORS_ALLOWED_ORIGINS` on the API and
`VITE_API_BASE` on the web service to the real URLs. The frontend reads `VITE_API_BASE` at
build time; locally it is empty and Vite proxies `/api`.
