from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .geocode import geocode
from .geo import corridor_points, cumulative_miles, point_at_miles, sample_miles
from .recommend import recommend_route, summarize_route
from .risk import classify_checkpoint
from .routing import fetch_three_routes
from .weather import (
    fetch_forecasts,
    forecast_days_needed,
    hourly_slice,
    weather_at,
)


ALLOWED_INTERVALS = {10, 25, 50}
HEATMAP_HOURS = 48
# Forecasts get unreliable past a week; also keeps the trip inside Open-Meteo's 16 days.
MAX_DEPARTURE_AHEAD = timedelta(days=7)
MAX_DEPARTURE_PAST = timedelta(hours=1)


# Forecast lookups snap to a 0.1-degree grid (~7 mi), finer than the weather
# models behind Open-Meteo. Overlapping routes and nearby checkpoints then share
# one forecast, which cuts a long trip from hundreds of lookups to a few dozen.
GRID_DEGREES = 0.1


def grid_key(lat: float, lon: float) -> tuple[float, float]:
    return (
        round(round(lat / GRID_DEGREES) * GRID_DEGREES, 4),
        round(round(lon / GRID_DEGREES) * GRID_DEGREES, 4),
    )


def validate_departure(departure: datetime, now: datetime) -> None:
    if departure < now - MAX_DEPARTURE_PAST:
        raise ValueError("Departure is in the past. Pick a time from now onward.")
    if departure > now + MAX_DEPARTURE_AHEAD:
        raise ValueError("Departure must be within 7 days, where forecasts are available.")


def _parse_departure(value: str) -> datetime:
    cleaned = value.strip().replace("Z", "+00:00")
    moment = datetime.fromisoformat(cleaned)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _departure_offset(anchor: datetime, departure: datetime) -> int | None:
    offset = round((departure - anchor).total_seconds() / 3600)
    offset = max(0, offset)
    return offset if offset <= HEATMAP_HOURS else None


def _segment_miles(marks: list[float], index: int) -> float:
    if len(marks) == 1:
        return 0.0
    start = marks[0] if index == 0 else (marks[index] + marks[index - 1]) / 2
    end = marks[-1] if index == len(marks) - 1 else (marks[index] + marks[index + 1]) / 2
    return end - start


def _build_checkpoints(
    route: dict,
    departure: datetime,
    interval: int,
    load_lbs: float,
    forecasts_by_key: dict,
) -> list[dict]:
    coords = route["geometry"]
    totals = cumulative_miles(coords)
    total_miles = totals[-1] if totals else route["distance_miles"]
    marks = sample_miles(total_miles, interval)
    duration = timedelta(minutes=route["duration_minutes"])
    checkpoints = []

    for index, mark in enumerate(marks):
        lat, lon = point_at_miles(coords, totals, mark)
        fraction = 0 if total_miles == 0 else mark / total_miles
        eta = departure + duration * fraction
        forecast = forecasts_by_key[grid_key(lat, lon)]
        weather = weather_at(forecast, eta)
        risk = classify_checkpoint(
            weather["wind_mph"],
            weather["rain_in_hr"],
            weather["snow_in_hr"],
            load_lbs,
        )
        checkpoints.append(
            {
                "index": index,
                "mile": round(mark, 1),
                "segment_miles": round(_segment_miles(marks, index), 2),
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "eta": eta.isoformat().replace("+00:00", "Z"),
                **weather,
                **risk,
            }
        )
    return checkpoints


def plan_trip(payload: dict) -> dict:
    origin_query = str(payload.get("origin", "")).strip()
    destination_query = str(payload.get("destination", "")).strip()
    departure_raw = str(payload.get("departure", "")).strip()
    try:
        load_lbs = float(payload.get("load_weight", 0))
        interval = int(payload.get("sample_interval", 25))
    except (TypeError, ValueError) as exc:
        raise ValueError("Load weight and sample interval must be numbers") from exc

    if not origin_query or not destination_query:
        raise ValueError("Origin and destination are required")
    if not departure_raw:
        raise ValueError("Departure date and time are required")
    if load_lbs <= 0:
        raise ValueError("Load weight must be greater than 0")
    if interval not in ALLOWED_INTERVALS:
        raise ValueError("Sample interval must be 10, 25, or 50 miles")

    try:
        departure = _parse_departure(departure_raw)
    except ValueError as exc:
        raise ValueError("Departure must be an ISO date and time") from exc
    now = datetime.now(timezone.utc)
    validate_departure(departure, now)

    origin = geocode(origin_query)
    destination = geocode(destination_query)

    routes = fetch_three_routes(
        (origin["lat"], origin["lon"]),
        (destination["lat"], destination["lon"]),
    )

    checkpoint_points = []
    for route in routes:
        totals = cumulative_miles(route["geometry"])
        total_miles = totals[-1] if totals else route["distance_miles"]
        for mark in sample_miles(total_miles, interval):
            lat, lon = point_at_miles(route["geometry"], totals, mark)
            checkpoint_points.append({"lat": lat, "lon": lon})

    heat_points = corridor_points([route["geometry"] for route in routes], 12)
    unique_points = []
    seen = set()
    for point in checkpoint_points + heat_points:
        key = grid_key(point["lat"], point["lon"])
        if key in seen:
            continue
        seen.add(key)
        unique_points.append({"lat": key[0], "lon": key[1]})

    latest_arrival = departure + timedelta(
        minutes=max(route["duration_minutes"] for route in routes)
    )
    latest_needed = max(latest_arrival, now + timedelta(hours=HEATMAP_HOURS))
    # Any ETA still outside the fetched days raises ForecastWindowError (a 400).
    days = forecast_days_needed(now, latest_needed)
    forecasts = fetch_forecasts(unique_points, forecast_days=days)
    # Open-Meteo snaps coordinates to its model grid, so key forecasts by request order.
    forecasts_by_key = {
        (point["lat"], point["lon"]): forecast
        for point, forecast in zip(unique_points, forecasts)
    }

    planned_routes = []
    for route in routes:
        checkpoints = _build_checkpoints(
            route, departure, interval, load_lbs, forecasts_by_key
        )
        summary = summarize_route(checkpoints, route["distance_miles"])
        planned_routes.append(
            {
                **route,
                "checkpoints": checkpoints,
                "summary": summary,
                "arrival": checkpoints[-1]["eta"] if checkpoints else departure.isoformat(),
            }
        )

    recommendation = recommend_route(planned_routes)
    anchor = now.replace(minute=0, second=0, microsecond=0)
    # Heatmap frames stay compact: one risk level per point per hour, with the
    # hour timestamps listed once. The slider then needs no further requests.
    heat_times = [
        (anchor + timedelta(hours=h)).isoformat().replace("+00:00", "Z")
        for h in range(HEATMAP_HOURS + 1)
    ]
    heatmap = []
    for point in heat_points:
        forecast = forecasts_by_key.get(grid_key(point["lat"], point["lon"]))
        if not forecast:
            continue
        risks = [
            classify_checkpoint(
                sample["wind_mph"], sample["rain_in_hr"], sample["snow_in_hr"], load_lbs
            )["risk"]
            for sample in hourly_slice(forecast, anchor, HEATMAP_HOURS)
        ]
        heatmap.append({"lat": point["lat"], "lon": point["lon"], "risk": risks})

    return {
        "origin": origin,
        "destination": destination,
        "departure": departure.isoformat().replace("+00:00", "Z"),
        "load_weight": load_lbs,
        "sample_interval": interval,
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "routes": planned_routes,
        "recommendation": recommendation,
        "heatmap": {
            "anchor": anchor.isoformat().replace("+00:00", "Z"),
            "hours": HEATMAP_HOURS,
            "times": heat_times,
            # Slider hour that matches departure (null if departure is past the slider).
            "departure_offset": _departure_offset(anchor, departure),
            "points": heatmap,
        },
    }
