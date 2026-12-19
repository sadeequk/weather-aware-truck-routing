from __future__ import annotations

from .risk import RISK_LEVELS, RISK_SCORE


def empty_miles_by_risk() -> dict[str, float]:
    return {level: 0.0 for level in RISK_LEVELS}


def summarize_route(checkpoints: list[dict], distance_miles: float) -> dict:
    miles_by_risk = empty_miles_by_risk()
    weighted_score = 0.0
    counted_miles = 0.0

    for checkpoint in checkpoints:
        segment = float(checkpoint["segment_miles"])
        risk = checkpoint["risk"]
        miles_by_risk[risk] += segment
        weighted_score += RISK_SCORE[risk] * segment
        counted_miles += segment

    avg_risk = weighted_score / counted_miles if counted_miles else 0.0
    worst = "Low"
    for checkpoint in checkpoints:
        if RISK_SCORE[checkpoint["risk"]] > RISK_SCORE[worst]:
            worst = checkpoint["risk"]

    return {
        "distance_miles": round(distance_miles, 2),
        "miles_by_risk": {key: round(value, 2) for key, value in miles_by_risk.items()},
        "no_travel_miles": round(miles_by_risk["No Travel"], 2),
        "severe_miles": round(miles_by_risk["Severe"], 2),
        "high_miles": round(miles_by_risk["High"], 2),
        "average_risk": round(avg_risk, 3),
        "worst_risk": worst,
        "checkpoint_count": len(checkpoints),
    }


def recommendation_key(route: dict) -> tuple:
    summary = route["summary"]
    return (
        summary["no_travel_miles"],
        summary["severe_miles"],
        summary["high_miles"],
        summary["average_risk"],
        route["duration_minutes"],
        route["distance_miles"],
    )


def recommend_route(routes: list[dict]) -> dict:
    ranked = sorted(routes, key=recommendation_key)
    winner = ranked[0]
    reasons = [
        "Fewest no-travel miles, then fewest severe miles, then fewest high-risk miles.",
        "Ties break on lowest average risk, then shortest travel time.",
    ]
    if winner["summary"]["no_travel_miles"] > 0:
        reasons.append(
            "Every option includes no-travel weather; this route still has the least exposure."
        )
    return {
        "route_id": winner["id"],
        "reasons": reasons,
        "ranking": [route["id"] for route in ranked],
    }
