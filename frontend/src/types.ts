export type RiskLevel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

export type Place = {
  query: string;
  label: string;
  lat: number;
  lon: number;
};

export type Checkpoint = {
  index: number;
  mile: number;
  segment_miles: number;
  lat: number;
  lon: number;
  eta: string;
  forecast_time: string;
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  wind_risk: RiskLevel;
  rain_risk: RiskLevel;
  snow_risk: RiskLevel;
  risk: RiskLevel;
  risk_score: number;
  drivers: string[];
};

export type RouteSummary = {
  distance_miles: number;
  miles_by_risk: Record<RiskLevel, number>;
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  average_risk: number;
  worst_risk: RiskLevel;
  checkpoint_count: number;
};

export type RouteOption = {
  id: string;
  name: string;
  distance_miles: number;
  duration_minutes: number;
  geometry: [number, number][];
  checkpoints: Checkpoint[];
  summary: RouteSummary;
  arrival: string;
};

export type HeatPoint = {
  lat: number;
  lon: number;
  /** Risk level per slider hour, index 0..48. */
  risk: RiskLevel[];
};

export type PlanResponse = {
  origin: Place;
  destination: Place;
  departure: string;
  load_weight: number;
  sample_interval: number;
  generated_at: string;
  routes: RouteOption[];
  recommendation: {
    route_id: string;
    reasons: string[];
    ranking: string[];
  };
  heatmap: {
    anchor: string;
    hours: number;
    times: string[];
    departure_offset: number | null;
    points: HeatPoint[];
  };
};

export type PlanRequest = {
  origin: string;
  destination: string;
  departure: string;
  load_weight: number;
  sample_interval: number;
};
