from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from .geo import haversine_miles, meters_to_miles, via_candidates
from .http import ExternalAPIError, get_json

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"


def _route_request(points: list[tuple[float, float]], alternatives: bool) -> list[dict]:
    coords = ";".join(f"{lon},{lat}" for lat, lon in points)
    data = get_json(
        f"{OSRM_URL}/{coords}",
        params={
            "alternatives": "true" if alternatives else "false",
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
        },
    )
    if data.get("code") != "Ok":
        raise ExternalAPIError("Routing service could not build a path for those locations")
    return data.get("routes") or []


def _normalize(raw: dict, index: int) -> dict:
    # ~1 m precision is plenty for drawing and sampling; keeps the payload small.
    geometry = [[round(lon, 5), round(lat, 5)] for lon, lat in raw["geometry"]["coordinates"]]
    distance_miles = meters_to_miles(raw["distance"])
    duration_minutes = raw["duration"] / 60
    return {
        "id": f"route-{index}",
        "distance_miles": round(distance_miles, 2),
        "duration_minutes": round(duration_minutes, 1),
        "geometry": geometry,
    }


def _is_duplicate(candidate: dict, existing: list[dict]) -> bool:
    for route in existing:
        distance_gap = abs(route["distance_miles"] - candidate["distance_miles"])
        duration_gap = abs(route["duration_minutes"] - candidate["duration_minutes"])
        if distance_gap < 4 and duration_gap < 6:
            return True
        mid_a = route["geometry"][len(route["geometry"]) // 2]
        mid_b = candidate["geometry"][len(candidate["geometry"]) // 2]
        if haversine_miles(mid_a[1], mid_a[0], mid_b[1], mid_b[0]) < 8:
            return True
    return False


def fetch_three_routes(
    origin: tuple[float, float], destination: tuple[float, float]
) -> list[dict]:
    raw_routes = _route_request([origin, destination], alternatives=True)
    routes = [_normalize(raw, i + 1) for i, raw in enumerate(raw_routes)]

    if len(routes) < 3:
        # Request every via-point corridor at once, then keep them in priority order.
        def via_route(via):
            try:
                return _route_request([origin, via, destination], alternatives=False)
            except ExternalAPIError:
                return []

        vias = via_candidates(origin, destination)
        with ThreadPoolExecutor(max_workers=len(vias)) as pool:
            results = list(pool.map(via_route, vias))
        for extra in results:
            if len(routes) >= 3:
                break
            if not extra:
                continue
            candidate = _normalize(extra[0], len(routes) + 1)
            if not _is_duplicate(candidate, routes):
                routes.append(candidate)

    if not routes:
        raise ExternalAPIError("No drivable route found between those locations")

    routes.sort(key=lambda route: route["duration_minutes"])
    labels = ["Fastest path", "Alternate corridor", "Third option"]
    trimmed = routes[:3]
    for i, route in enumerate(trimmed):
        route["id"] = f"route-{i + 1}"
        route["name"] = labels[i] if i < len(labels) else f"Route {i + 1}"
    return trimmed
