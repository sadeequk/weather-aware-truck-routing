import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import type { HeatPoint, RiskLevel } from "../types";
import { RISK_COLORS } from "../risk";

type HeatLayerProps = {
  points: HeatPoint[];
  hourOffset: number;
  visible: boolean;
};

const PANE = "risk-heat";
// Each corridor sample covers roughly the 12-mile spacing between samples.
const RADIUS_METERS = 14_000;

function riskAt(point: HeatPoint, hourOffset: number): RiskLevel {
  return point.risk[hourOffset] ?? point.risk[point.risk.length - 1] ?? "Low";
}

/**
 * Corridor weather heatmap.
 *
 * Each sample is a solid circle coloured by its risk level, drawn on its own
 * canvas pane. Opacity and blur are applied to the pane as a whole, so overlapping
 * circles blend into a soft band but never change colour: a corridor of Low
 * points always reads green. (An additive heatmap would turn dense Low areas red.)
 *
 * Circles are built once per plan; the slider only restyles them.
 */
export default function HeatLayer({ points, hourOffset, visible }: HeatLayerProps) {
  const map = useMap();
  const groupRef = useRef<L.LayerGroup | null>(null);
  const circlesRef = useRef<L.Circle[]>([]);
  const hourRef = useRef(hourOffset);
  hourRef.current = hourOffset;

  // Pane + renderer, once per map.
  const rendererRef = useRef<L.Canvas | null>(null);
  if (!rendererRef.current) {
    if (!map.getPane(PANE)) {
      const pane = map.createPane(PANE);
      pane.style.zIndex = "350"; // above tiles (200), below routes (400)
      pane.style.opacity = "0.45";
      pane.style.filter = "blur(10px)";
      pane.style.pointerEvents = "none";
    }
    rendererRef.current = L.canvas({ pane: PANE, padding: 0.5 });
  }

  useEffect(() => {
    const renderer = rendererRef.current!;
    const circles = points.map(
      (point) =>
        L.circle([point.lat, point.lon], {
          renderer,
          pane: PANE,
          radius: RADIUS_METERS,
          stroke: false,
          fillOpacity: 1,
          fillColor: RISK_COLORS[riskAt(point, hourRef.current)],
          interactive: false,
        }),
    );
    const group = L.layerGroup(circles);
    circlesRef.current = circles;
    groupRef.current = group;
    return () => {
      map.removeLayer(group);
      groupRef.current = null;
      circlesRef.current = [];
    };
  }, [map, points]);

  useEffect(() => {
    const group = groupRef.current;
    if (!group) return;
    if (visible) group.addTo(map);
    else map.removeLayer(group);
  }, [map, points, visible]);

  useEffect(() => {
    circlesRef.current.forEach((circle, i) => {
      const color = RISK_COLORS[riskAt(points[i], hourOffset)];
      if (circle.options.fillColor !== color) circle.setStyle({ fillColor: color });
    });
  }, [points, hourOffset]);

  return null;
}
