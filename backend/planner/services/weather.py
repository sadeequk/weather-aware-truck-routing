from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from django.core.cache import cache

from .http import ExternalAPIError, get_json

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 40
MAX_FORECAST_DAYS = 16  # Open-Meteo limit
# A checkpoint ETA must land within this many seconds of an hourly forecast value.
MAX_MATCH_SECONDS = 90 * 60


class ForecastWindowError(ValueError):
    """The requested time is outside the forecast data we have."""


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _hour_key(moment: datetime) -> str:
    utc = _as_utc(moment).replace(minute=0, second=0, microsecond=0)
    return utc.strftime("%Y-%m-%dT%H:00")


def _nearest_index(times: list[str], moment: datetime) -> int:
    """Index of the hourly value closest to `moment`.

    Raises ForecastWindowError instead of silently clamping to the first or last
    hour when the moment falls outside the forecast.
    """
    target = _as_utc(moment)
    best_i = 0
    best_delta = None
    for i, stamp in enumerate(times):
        hour = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)
        delta = abs((hour - target).total_seconds())
        if best_delta is None or delta < best_delta:
            best_delta = delta
            best_i = i
    if best_delta is None or best_delta > MAX_MATCH_SECONDS:
        raise ForecastWindowError(
            f"No forecast is available for {target.strftime('%Y-%m-%d %H:%M')} UTC"
        )
    return best_i


def forecast_days_needed(now: datetime, last_moment: datetime) -> int:
    """Days of forecast (counted from today 00:00 UTC) needed to cover last_moment."""
    today = _as_utc(now).replace(hour=0, minute=0, second=0, microsecond=0)
    span = _as_utc(last_moment) - today
    days = int(span.total_seconds() // 86400) + 1
    return max(1, min(MAX_FORECAST_DAYS, days))


def _normalize_payload(payload: dict) -> dict:
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    wind = hourly.get("wind_speed_10m") or []
    gusts = hourly.get("wind_gusts_10m") or []
    rain = hourly.get("rain") or hourly.get("precipitation") or []
    snow = hourly.get("snowfall") or []
    return {
        "lat": payload.get("latitude"),
        "lon": payload.get("longitude"),
        "times": times,
        "wind_mph": wind,
        "gust_mph": gusts,
        "rain_in_hr": rain,
        "snow_in_hr": snow,
    }


def _fetch_batch(batch: list[dict], forecast_days: int) -> list[dict]:
    raw_key = f"d{forecast_days}|" + "|".join(
        f"{round(p['lat'], 3)},{round(p['lon'], 3)}" for p in batch
    )
    cache_key = "wx:" + hashlib.sha1(raw_key.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached:
        return cached

    data = get_json(
        OPEN_METEO_URL,
        params={
            "latitude": ",".join(str(p["lat"]) for p in batch),
            "longitude": ",".join(str(p["lon"]) for p in batch),
            "hourly": "wind_speed_10m,wind_gusts_10m,rain,precipitation,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "forecast_days": forecast_days,
            "timezone": "UTC",
        },
        timeout=25,
    )
    payloads = data if isinstance(data, list) else [data]
    if len(payloads) != len(batch):
        raise ExternalAPIError("Weather service returned an unexpected batch size")
    normalized = [_normalize_payload(item) for item in payloads]
    cache.set(cache_key, normalized, timeout=60 * 20)
    return normalized


def fetch_forecasts(points: list[dict], forecast_days: int = 3) -> list[dict]:
    """Hourly forecasts for each point, in input order. Batches are fetched in parallel."""
    if not points:
        return []
    batches = [points[i : i + BATCH_SIZE] for i in range(0, len(points), BATCH_SIZE)]
    with ThreadPoolExecutor(max_workers=min(4, len(batches))) as pool:
        results = list(pool.map(lambda batch: _fetch_batch(batch, forecast_days), batches))
    return [forecast for batch in results for forecast in batch]


def weather_at(forecast: dict, moment: datetime) -> dict:
    times = forecast["times"]
    if not times:
        raise ExternalAPIError("Weather service returned no hourly forecast")
    index = _nearest_index(times, moment)
    wind = float(forecast["wind_mph"][index] or 0)
    gust = float(forecast["gust_mph"][index] or 0)
    rain = float(forecast["rain_in_hr"][index] or 0)
    snow = float(forecast["snow_in_hr"][index] or 0)
    return {
        "forecast_time": times[index] + "Z",
        "wind_mph": round(wind, 2),
        "gust_mph": round(gust, 2),
        "rain_in_hr": round(rain, 3),
        "snow_in_hr": round(snow, 3),
    }


def hourly_slice(forecast: dict, start: datetime, hours: int = 48) -> list[dict]:
    start_utc = _as_utc(start).replace(minute=0, second=0, microsecond=0)
    slices = []
    for offset in range(hours + 1):
        moment = start_utc + timedelta(hours=offset)
        sample = weather_at(forecast, moment)
        sample["hour_offset"] = offset
        slices.append(sample)
    return slices
