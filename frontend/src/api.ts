import type { PlanRequest, PlanResponse } from "./types";

// Empty in dev (Vite proxies /api). Set VITE_API_BASE to the backend URL for a hosted build.
const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

export async function planTrip(payload: PlanRequest): Promise<PlanResponse> {
  const response = await fetch(`${API_BASE}/api/plan/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "Could not plan this trip");
  }
  return data as PlanResponse;
}
