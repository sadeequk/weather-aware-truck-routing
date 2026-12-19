from __future__ import annotations

import hashlib

from django.core.cache import cache

from .http import ExternalAPIError, get_json

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"


def geocode(query: str) -> dict:
    cleaned = query.strip()
    if not cleaned:
        raise ExternalAPIError("Location is required", status_code=400)

    cache_key = "geocode:" + hashlib.sha1(cleaned.lower().encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached:
        return cached

    results = get_json(
        NOMINATIM_URL,
        params={"q": cleaned, "format": "json", "limit": 1, "addressdetails": 0},
    )
    if not results:
        raise ExternalAPIError(f"Could not find location: {cleaned}", status_code=400)

    hit = results[0]
    payload = {
        "query": cleaned,
        "label": hit.get("display_name", cleaned),
        "lat": float(hit["lat"]),
        "lon": float(hit["lon"]),
    }
    cache.set(cache_key, payload, timeout=60 * 60 * 12)
    return payload
