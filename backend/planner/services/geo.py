from __future__ import annotations

import math
from typing import Iterable

METERS_PER_MILE = 1609.344
EARTH_RADIUS_MILES = 3958.7613


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def destination_point(
    lat: float, lon: float, bearing_deg: float, distance_miles: float
) -> tuple[float, float]:
    angular = distance_miles / EARTH_RADIUS_MILES
    bearing = math.radians(bearing_deg)
    phi1 = math.radians(lat)
    lambda1 = math.radians(lon)

    phi2 = math.asin(
        math.sin(phi1) * math.cos(angular)
        + math.cos(phi1) * math.sin(angular) * math.cos(bearing)
    )
    lambda2 = lambda1 + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(phi1),
        math.cos(angular) - math.sin(phi1) * math.sin(phi2),
    )
    return math.degrees(phi2), (math.degrees(lambda2) + 540) % 360 - 180


def initial_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    y = math.sin(d_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        d_lambda
    )
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def interpolate(
    lat1: float, lon1: float, lat2: float, lon2: float, fraction: float
) -> tuple[float, float]:
    return lat1 + (lat2 - lat1) * fraction, lon1 + (lon2 - lon1) * fraction


def cumulative_miles(coords: list[list[float]]) -> list[float]:
    """coords are [lon, lat] GeoJSON pairs."""
    totals = [0.0]
    for i in range(1, len(coords)):
        lon1, lat1 = coords[i - 1]
        lon2, lat2 = coords[i]
        totals.append(totals[-1] + haversine_miles(lat1, lon1, lat2, lon2))
    return totals


def point_at_miles(
    coords: list[list[float]], totals: list[float], target_miles: float
) -> tuple[float, float]:
    if not coords:
        raise ValueError("Route geometry is empty")
    if target_miles <= 0:
        lon, lat = coords[0]
        return lat, lon
    if target_miles >= totals[-1]:
        lon, lat = coords[-1]
        return lat, lon

    for i in range(1, len(totals)):
        if totals[i] >= target_miles:
            span = totals[i] - totals[i - 1]
            fraction = 0 if span == 0 else (target_miles - totals[i - 1]) / span
            lon1, lat1 = coords[i - 1]
            lon2, lat2 = coords[i]
            lat, lon = interpolate(lat1, lon1, lat2, lon2, fraction)
            return lat, lon

    lon, lat = coords[-1]
    return lat, lon


def sample_miles(total_miles: float, interval: float) -> list[float]:
    marks = [0.0]
    cursor = interval
    while cursor < total_miles - 0.05:
        marks.append(round(cursor, 4))
        cursor += interval
    if total_miles > 0:
        marks.append(round(total_miles, 4))
    # Deduplicate origin/destination on very short trips.
    unique: list[float] = []
    for mark in marks:
        if not unique or abs(mark - unique[-1]) > 0.05:
            unique.append(mark)
    return unique


def corridor_points(
    routes: Iterable[list[list[float]]], interval_miles: float = 12.0
) -> list[dict]:
    points: list[dict] = []
    for coords in routes:
        if len(coords) < 2:
            continue
        totals = cumulative_miles(coords)
        for mark in sample_miles(totals[-1], interval_miles):
            lat, lon = point_at_miles(coords, totals, mark)
            if any(
                haversine_miles(lat, lon, existing["lat"], existing["lon"]) < 6
                for existing in points
            ):
                continue
            points.append({"lat": round(lat, 5), "lon": round(lon, 5)})
    return points


def via_candidates(
    origin: tuple[float, float], destination: tuple[float, float]
) -> list[tuple[float, float]]:
    lat1, lon1 = origin
    lat2, lon2 = destination
    mid_lat, mid_lon = interpolate(lat1, lon1, lat2, lon2, 0.5)
    bearing = initial_bearing(lat1, lon1, lat2, lon2)
    span = max(haversine_miles(lat1, lon1, lat2, lon2) * 0.22, 35)
    left = destination_point(mid_lat, mid_lon, (bearing + 90) % 360, span)
    right = destination_point(mid_lat, mid_lon, (bearing - 90) % 360, span)
    far_left = destination_point(mid_lat, mid_lon, (bearing + 90) % 360, span * 1.6)
    far_right = destination_point(mid_lat, mid_lon, (bearing - 90) % 360, span * 1.6)
    return [left, right, far_left, far_right]
