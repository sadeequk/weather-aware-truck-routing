from __future__ import annotations

from typing import Literal

RiskLevel = Literal["Low", "Moderate", "High", "Severe", "No Travel"]

RISK_LEVELS: list[RiskLevel] = ["Low", "Moderate", "High", "Severe", "No Travel"]
RISK_SCORE: dict[RiskLevel, int] = {
    "Low": 1,
    "Moderate": 2,
    "High": 3,
    "Severe": 4,
    "No Travel": 5,
}


def _max_risk(*levels: RiskLevel) -> RiskLevel:
    return max(levels, key=lambda level: RISK_SCORE[level])


def classify_wind(mph: float) -> RiskLevel:
    if mph < 25:
        return "Low"
    if mph < 35:
        return "Moderate"
    if mph < 45:
        return "High"
    if mph < 55:
        return "Severe"
    return "No Travel"


def classify_rain(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour < 0.10:
        return "Low"
    if inches_per_hour <= 0.25:
        return "Moderate"
    if inches_per_hour <= 0.50:
        return "High"
    if inches_per_hour <= 1.00:
        return "Severe"
    return "No Travel"


def classify_snow(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour < 0.5:
        return "Low"
    if inches_per_hour <= 1.0:
        return "Moderate"
    if inches_per_hour <= 2.0:
        return "High"
    if inches_per_hour <= 3.0:
        return "Severe"
    return "No Travel"


def apply_load_rules(wind_mph: float, load_lbs: float, wind_risk: RiskLevel) -> RiskLevel:
    if wind_mph >= 55:
        return "No Travel"
    if 45 <= wind_mph < 55 and load_lbs > 30000:
        return "No Travel"
    if 35 <= wind_mph < 45 and load_lbs > 40000:
        return "Severe"
    return wind_risk


def classify_checkpoint(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lbs: float,
) -> dict:
    wind_risk = apply_load_rules(wind_mph, load_lbs, classify_wind(wind_mph))
    rain_risk = classify_rain(rain_in_hr)
    snow_risk = classify_snow(snow_in_hr)
    overall = _max_risk(wind_risk, rain_risk, snow_risk)
    drivers = []
    if wind_risk == overall:
        drivers.append("wind")
    if rain_risk == overall:
        drivers.append("rain")
    if snow_risk == overall:
        drivers.append("snow")
    return {
        "wind_risk": wind_risk,
        "rain_risk": rain_risk,
        "snow_risk": snow_risk,
        "risk": overall,
        "risk_score": RISK_SCORE[overall],
        "drivers": drivers,
    }
