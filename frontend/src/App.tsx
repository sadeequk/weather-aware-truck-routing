import { useMemo, useState, type FormEvent } from "react";
import { planTrip } from "./api";
import TripMap from "./components/TripMap";
import {
  RISK_COLORS,
  formatDuration,
  formatLbs,
  formatWhen,
  localInputValue,
} from "./risk";
import type { PlanResponse, RiskLevel } from "./types";

const SAMPLE = {
  origin: "Chicago, IL",
  destination: "St. Louis, MO",
  load_weight: 42000,
  sample_interval: 25,
};

const RISK_ORDER: RiskLevel[] = ["Low", "Moderate", "High", "Severe", "No Travel"];

export default function App() {
  const [origin, setOrigin] = useState(SAMPLE.origin);
  const [destination, setDestination] = useState(SAMPLE.destination);
  const [departure, setDeparture] = useState(localInputValue(new Date(Date.now() + 60 * 60 * 1000)));
  const [loadWeight, setLoadWeight] = useState(SAMPLE.load_weight);
  const [interval, setInterval] = useState(SAMPLE.sample_interval);
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [hourOffset, setHourOffset] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedRoute = useMemo(
    () => plan?.routes.find((route) => route.id === selectedRouteId) ?? plan?.routes[0] ?? null,
    [plan, selectedRouteId],
  );
  const recommendedRoute = plan?.routes.find(
    (route) => route.id === plan.recommendation.route_id,
  );

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const result = await planTrip({
        origin,
        destination,
        departure: new Date(departure).toISOString(),
        load_weight: Number(loadWeight),
        sample_interval: Number(interval),
      });
      setPlan(result);
      setSelectedRouteId(result.recommendation.route_id);
      setHourOffset(result.heatmap.departure_offset ?? 0);
    } catch (err) {
      setPlan(null);
      setSelectedRouteId(null);
      setError(err instanceof Error ? err.message : "Planning failed");
    } finally {
      setLoading(false);
    }
  }

  const heatStamp = plan?.heatmap.times[hourOffset];
  const departureOffset = plan?.heatmap.departure_offset ?? null;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="mark" aria-hidden="true" />
          <div>
            <h1>LaneSafe</h1>
            <p>Dispatch weather along the route</p>
          </div>
        </div>
        <p className="status">
          {plan
            ? `${plan.origin.query} to ${plan.destination.query} · ${formatLbs(plan.load_weight)}`
            : "Enter a trip to compare three corridors"}
        </p>
      </header>

      <main className="layout">
        <aside className="panel">
          <form className="sheet form" onSubmit={onSubmit}>
            <div className="sheet-head">
              <h2>Trip</h2>
              <span>Weather is scored at arrival time</span>
            </div>
            <label>
              Origin
              <input value={origin} onChange={(e) => setOrigin(e.target.value)} required />
            </label>
            <label>
              Destination
              <input
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                required
              />
            </label>
            <label>
              Departure
              <input
                type="datetime-local"
                value={departure}
                onChange={(e) => setDeparture(e.target.value)}
                required
              />
            </label>
            <div className="row">
              <label>
                Load weight
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={loadWeight}
                  onChange={(e) => setLoadWeight(Number(e.target.value))}
                  required
                />
              </label>
              <label>
                Check weather every
                <select
                  value={interval}
                  onChange={(e) => setInterval(Number(e.target.value))}
                >
                  <option value={10}>10 miles</option>
                  <option value={25}>25 miles</option>
                  <option value={50}>50 miles</option>
                </select>
              </label>
            </div>
            <button type="submit" disabled={loading}>
              {loading ? "Checking routes and weather…" : "Compare routes"}
            </button>
            {error && <p className="error">{error}</p>}
          </form>

          {!plan && !loading && (
            <section className="sheet empty">
              <h2>No trip scored yet</h2>
              <p>
                LaneSafe builds three driving routes, samples wind, rain, and snow at the
                truck’s ETA, then ranks the corridors for this load.
              </p>
            </section>
          )}

          {plan && selectedRoute && recommendedRoute && (
            <>
              <section className="sheet recommend">
                <p className="kicker">Recommended for this load</p>
                <h2>{recommendedRoute.name}</h2>
                <p>
                  Lowest no-travel miles, then severe miles, then high-risk miles. If those
                  match, the quieter average risk and shorter drive win.
                </p>
                <dl className="stat-row">
                  <div>
                    <dt>Drive</dt>
                    <dd>{formatDuration(recommendedRoute.duration_minutes)}</dd>
                  </div>
                  <div>
                    <dt>Distance</dt>
                    <dd>{recommendedRoute.distance_miles.toFixed(0)} mi</dd>
                  </div>
                  <div>
                    <dt>Worst stretch</dt>
                    <dd>{recommendedRoute.summary.worst_risk}</dd>
                  </div>
                </dl>
              </section>

              <section className="route-list">
                {plan.routes.map((route, index) => {
                  const recommended = route.id === plan.recommendation.route_id;
                  const active = route.id === selectedRoute.id;
                  return (
                    <button
                      key={route.id}
                      className={`sheet route-card ${active ? "active" : ""}`}
                      onClick={() => setSelectedRouteId(route.id)}
                      type="button"
                    >
                      <div className="route-card-head">
                        <strong>
                          {index + 1}. {route.name}
                        </strong>
                        {recommended && <span className="pill">Use this</span>}
                      </div>
                      <div className="metrics">
                        <span>{route.distance_miles.toFixed(0)} mi</span>
                        <span>{formatDuration(route.duration_minutes)}</span>
                        <span>Arrives {formatWhen(route.arrival)}</span>
                      </div>
                      <div className="risk-bars" aria-hidden="true">
                        {RISK_ORDER.map((level) => (
                          <span
                            key={level}
                            title={`${level}: ${route.summary.miles_by_risk[level]} mi`}
                            style={{
                              width: `${(route.summary.miles_by_risk[level] / route.distance_miles) * 100}%`,
                              background: RISK_COLORS[level],
                            }}
                          />
                        ))}
                      </div>
                      <p className="muted">
                        Severe {route.summary.severe_miles} mi · High {route.summary.high_miles} mi
                        · Average risk {route.summary.average_risk.toFixed(2)}
                      </p>
                    </button>
                  );
                })}
              </section>

              <section className="sheet checkpoints">
                <div className="section-head">
                  <h3>{selectedRoute.name}</h3>
                  <span className="muted">Every {plan.sample_interval} mi</span>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Mile</th>
                        <th>ETA</th>
                        <th>Wind</th>
                        <th>Rain</th>
                        <th>Snow</th>
                        <th>Risk</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedRoute.checkpoints.map((checkpoint) => (
                        <tr key={checkpoint.index}>
                          <td>{checkpoint.mile}</td>
                          <td>{formatWhen(checkpoint.eta)}</td>
                          <td>{checkpoint.wind_mph} mph</td>
                          <td>{checkpoint.rain_in_hr} in/hr</td>
                          <td>{checkpoint.snow_in_hr} in/hr</td>
                          <td>
                            <span
                              className="risk-chip"
                              style={{ color: RISK_COLORS[checkpoint.risk] }}
                            >
                              {checkpoint.risk}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </aside>

        <section className="map-pane">
          <TripMap
            plan={plan}
            selectedRouteId={selectedRouteId}
            hourOffset={hourOffset}
            showHeatmap={showHeatmap}
            onSelectRoute={setSelectedRouteId}
          />
          {loading && <div className="map-busy">Scoring weather along each corridor…</div>}
          <div className="map-overlay">
            <div className="legend">
              {RISK_ORDER.map((level) => (
                <span key={level}>
                  <i style={{ background: RISK_COLORS[level] }} />
                  {level}
                </span>
              ))}
            </div>
            <label className="heat-toggle">
              <input
                type="checkbox"
                checked={showHeatmap}
                onChange={(e) => setShowHeatmap(e.target.checked)}
              />
              Show corridor weather
            </label>
            <div className="slider-block">
              <div className="slider-head">
                <strong>
                  Forecast +{hourOffset} hr
                  {departureOffset === hourOffset && " · departure"}
                </strong>
                <span>
                  {heatStamp ? formatWhen(heatStamp) : "Available after a trip is scored"}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={48}
                value={hourOffset}
                disabled={!plan}
                onChange={(e) => setHourOffset(Number(e.target.value))}
              />
              {departureOffset !== null && (
                <button
                  type="button"
                  className="link-button"
                  disabled={hourOffset === departureOffset}
                  onClick={() => setHourOffset(departureOffset)}
                >
                  Jump to departure (+{departureOffset} hr)
                </button>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
