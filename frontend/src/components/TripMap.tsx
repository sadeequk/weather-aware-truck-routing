import { useEffect, useMemo } from "react";
import {
  CircleMarker,
  MapContainer,
  Pane,
  Polyline,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import type { LatLngBoundsExpression, LatLngExpression } from "leaflet";
import type { PlanResponse, RouteOption } from "../types";
import { RISK_COLORS, formatDuration, formatWhen } from "../risk";
import HeatLayer from "./HeatLayer";

type TripMapProps = {
  plan: PlanResponse | null;
  selectedRouteId: string | null;
  hourOffset: number;
  showHeatmap: boolean;
  onSelectRoute: (routeId: string) => void;
};

function MapSync({ plan }: { plan: PlanResponse | null }) {
  const map = useMap();
  useEffect(() => {
    // Fit without animation: overlapping animated fits leave Leaflet mid-zoom.
    const fit = () => {
      map.invalidateSize({ animate: false });
      if (!plan) return;
      const coords = plan.routes.flatMap((route) =>
        route.geometry.map(([lon, lat]) => [lat, lon] as [number, number]),
      );
      if (coords.length === 0) return;
      const bounds: LatLngBoundsExpression = coords;
      map.fitBounds(bounds, {
        animate: false,
        paddingTopLeft: [48, 48],
        // Leave room for the legend / slider overlay at the bottom.
        paddingBottomRight: [48, 168],
      });
    };

    fit();
    let timer = 0;
    const observer = new ResizeObserver(() => {
      window.clearTimeout(timer);
      timer = window.setTimeout(fit, 120);
    });
    observer.observe(map.getContainer());
    return () => {
      observer.disconnect();
      window.clearTimeout(timer);
    };
  }, [map, plan]);
  return null;
}

function routeLatLngs(route: RouteOption): LatLngExpression[] {
  return route.geometry.map(([lon, lat]) => [lat, lon]);
}

export default function TripMap({
  plan,
  selectedRouteId,
  hourOffset,
  showHeatmap,
  onSelectRoute,
}: TripMapProps) {
  const selected = useMemo(
    () => plan?.routes.find((route) => route.id === selectedRouteId) ?? plan?.routes[0],
    [plan, selectedRouteId],
  );

  return (
    <MapContainer
      className="map"
      center={[39.5, -98.35]}
      zoom={4}
      scrollWheelZoom
      preferCanvas
    >
      {/* Esri Light Gray: fast, keyless, and muted so risk colours stand out.
          (The public OSM tile server throttles bursts of tile requests.) */}
      <TileLayer
        attribution='Tiles &copy; <a href="https://www.esri.com">Esri</a> &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors'
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
        maxZoom={16}
        keepBuffer={4}
      />
      {/* Place labels above the heatmap (350) but below routes (400), never clickable. */}
      <Pane name="labels" style={{ zIndex: 360, pointerEvents: "none" }}>
        <TileLayer
          url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
          maxZoom={16}
        />
      </Pane>
      <MapSync plan={plan} />
      {plan && (
        <HeatLayer
          points={plan.heatmap.points}
          hourOffset={hourOffset}
          visible={showHeatmap}
        />
      )}
      {/* Selected route drawn last so it sits on top. */}
      {plan &&
        [...plan.routes]
          .sort((a, b) => Number(a.id === selected?.id) - Number(b.id === selected?.id))
          .map((route) => {
            const active = route.id === selected?.id;
            const recommended = route.id === plan.recommendation.route_id;
            const index = plan.routes.indexOf(route) + 1;
            return (
              <Polyline
                key={`${route.id}-${active ? "on" : "off"}`}
                positions={routeLatLngs(route)}
                eventHandlers={{ click: () => onSelectRoute(route.id) }}
                pathOptions={{
                  color: recommended ? "#1d4e89" : active ? "#1f1a17" : "#8a8178",
                  weight: active ? 6 : 4,
                  opacity: active ? 0.95 : 0.55,
                }}
              >
                <Tooltip sticky>
                  <strong>
                    {index}. {route.name}
                    {recommended ? " · Recommended" : ""}
                  </strong>
                  <div>
                    {route.distance_miles.toFixed(0)} mi · {formatDuration(route.duration_minutes)}
                  </div>
                  <div>Arrives {formatWhen(route.arrival)}</div>
                  <div>
                    No travel {route.summary.no_travel_miles} mi · Severe{" "}
                    {route.summary.severe_miles} mi · High {route.summary.high_miles} mi
                  </div>
                  <div>
                    Avg risk {route.summary.average_risk.toFixed(2)} · Worst{" "}
                    {route.summary.worst_risk}
                  </div>
                  {!active && <em>Click to select</em>}
                </Tooltip>
              </Polyline>
            );
          })}
      {plan && (
        <>
          <CircleMarker
            center={[plan.origin.lat, plan.origin.lon]}
            radius={8}
            pathOptions={{
              color: "#1f1a17",
              weight: 2,
              fillColor: "#f7f4ee",
              fillOpacity: 1,
            }}
          >
            <Tooltip direction="top" offset={[0, -8]} permanent>
              Origin
            </Tooltip>
          </CircleMarker>
          <CircleMarker
            center={[plan.destination.lat, plan.destination.lon]}
            radius={8}
            pathOptions={{
              color: "#1f1a17",
              weight: 2,
              fillColor: "#c45c26",
              fillOpacity: 1,
            }}
          >
            <Tooltip direction="top" offset={[0, -8]} permanent>
              Destination
            </Tooltip>
          </CircleMarker>
        </>
      )}
      {plan &&
        [...plan.routes]
          .sort((a, b) => Number(a.id === selected?.id) - Number(b.id === selected?.id))
          .flatMap((route) => {
            const active = route.id === selected?.id;
            return route.checkpoints.map((checkpoint) => (
              <CircleMarker
                key={`${route.id}-${checkpoint.index}-${active ? "on" : "off"}`}
                center={[checkpoint.lat, checkpoint.lon]}
                radius={active ? 5 : 3}
                eventHandlers={active ? undefined : { click: () => onSelectRoute(route.id) }}
                pathOptions={{
                  color: "#fffdf8",
                  weight: active ? 1.5 : 1,
                  fillColor: RISK_COLORS[checkpoint.risk],
                  fillOpacity: active ? 0.95 : 0.6,
                }}
              >
                <Tooltip direction="top" offset={[0, -6]}>
                  <strong>
                    {route.name} · Mile {checkpoint.mile} · {checkpoint.risk}
                  </strong>
                  <div>ETA {formatWhen(checkpoint.eta)}</div>
                  <div>
                    Wind {checkpoint.wind_mph} mph · Rain {checkpoint.rain_in_hr} in/hr · Snow{" "}
                    {checkpoint.snow_in_hr} in/hr
                  </div>
                  {checkpoint.risk !== "Low" && <div>Driven by {checkpoint.drivers.join(", ")}</div>}
                </Tooltip>
              </CircleMarker>
            ));
          })}
    </MapContainer>
  );
}
