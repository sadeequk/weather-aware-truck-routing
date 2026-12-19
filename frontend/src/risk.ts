import type { RiskLevel } from "./types";

export const RISK_COLORS: Record<RiskLevel, string> = {
  Low: "#2f7d4a",
  Moderate: "#c4922a",
  High: "#d06a1f",
  Severe: "#b42318",
  "No Travel": "#6d28d9",
};

export const RISK_SCORE: Record<RiskLevel, number> = {
  Low: 1,
  Moderate: 2,
  High: 3,
  Severe: 4,
  "No Travel": 5,
};

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  if (hours === 0) return `${mins} min`;
  return `${hours} hr ${mins} min`;
}

export function formatWhen(iso: string): string {
  return new Date(iso).toLocaleString([], {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatLbs(value: number): string {
  return `${value.toLocaleString()} lb`;
}

export function localInputValue(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
