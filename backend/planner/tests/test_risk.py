from django.test import SimpleTestCase

from planner.services.recommend import recommend_route, summarize_route
from planner.services.risk import classify_checkpoint, classify_rain, classify_snow, classify_wind


class RiskClassificationTests(SimpleTestCase):
    def test_wind_bands(self):
        self.assertEqual(classify_wind(24.9), "Low")
        self.assertEqual(classify_wind(25), "Moderate")
        self.assertEqual(classify_wind(34.9), "Moderate")
        self.assertEqual(classify_wind(35), "High")
        self.assertEqual(classify_wind(44.9), "High")
        self.assertEqual(classify_wind(45), "Severe")
        self.assertEqual(classify_wind(54.9), "Severe")
        self.assertEqual(classify_wind(55), "No Travel")

    def test_rain_bands(self):
        self.assertEqual(classify_rain(0.09), "Low")
        self.assertEqual(classify_rain(0.10), "Moderate")
        self.assertEqual(classify_rain(0.25), "Moderate")
        self.assertEqual(classify_rain(0.26), "High")
        self.assertEqual(classify_rain(0.50), "High")
        self.assertEqual(classify_rain(0.51), "Severe")
        self.assertEqual(classify_rain(1.00), "Severe")
        self.assertEqual(classify_rain(1.01), "No Travel")

    def test_snow_bands(self):
        self.assertEqual(classify_snow(0.49), "Low")
        self.assertEqual(classify_snow(0.5), "Moderate")
        self.assertEqual(classify_snow(1.0), "Moderate")
        self.assertEqual(classify_snow(1.1), "High")
        self.assertEqual(classify_snow(2.0), "High")
        self.assertEqual(classify_snow(2.1), "Severe")
        self.assertEqual(classify_snow(3.0), "Severe")
        self.assertEqual(classify_snow(3.1), "No Travel")

    def test_load_rules(self):
        light = classify_checkpoint(50, 0, 0, 28000)
        self.assertEqual(light["risk"], "Severe")

        heavy_severe_wind = classify_checkpoint(50, 0, 0, 32000)
        self.assertEqual(heavy_severe_wind["risk"], "No Travel")

        heavy_high_wind = classify_checkpoint(40, 0, 0, 41000)
        self.assertEqual(heavy_high_wind["risk"], "Severe")

        any_load_gale = classify_checkpoint(55, 0, 0, 10000)
        self.assertEqual(any_load_gale["risk"], "No Travel")

        medium_high_wind = classify_checkpoint(40, 0, 0, 35000)
        self.assertEqual(medium_high_wind["risk"], "High")


class RecommendationTests(SimpleTestCase):
    def _route(self, route_id, severe, high, avg, minutes, no_travel=0):
        checkpoints = []
        if no_travel:
            checkpoints.append({"risk": "No Travel", "segment_miles": no_travel})
        if severe:
            checkpoints.append({"risk": "Severe", "segment_miles": severe})
        if high:
            checkpoints.append({"risk": "High", "segment_miles": high})
        remaining = max(0, 100 - no_travel - severe - high)
        checkpoints.append({"risk": "Low", "segment_miles": remaining})
        summary = summarize_route(checkpoints, 100)
        summary["average_risk"] = avg
        return {
            "id": route_id,
            "duration_minutes": minutes,
            "distance_miles": 100,
            "summary": summary,
        }

    def test_prefers_fewer_severe_miles_over_time(self):
        slower_safer = self._route("safe", severe=0, high=10, avg=1.2, minutes=400)
        faster_riskier = self._route("fast", severe=20, high=0, avg=1.6, minutes=300)
        result = recommend_route([faster_riskier, slower_safer])
        self.assertEqual(result["route_id"], "safe")

    def test_prefers_fewer_high_miles_when_severe_ties(self):
        a = self._route("a", severe=5, high=30, avg=1.8, minutes=300)
        b = self._route("b", severe=5, high=10, avg=1.4, minutes=320)
        result = recommend_route([a, b])
        self.assertEqual(result["route_id"], "b")

    def test_no_travel_miles_rank_before_severe(self):
        a = self._route("a", severe=0, high=0, avg=1.5, minutes=200, no_travel=5)
        b = self._route("b", severe=40, high=0, avg=2.0, minutes=300)
        self.assertEqual(recommend_route([a, b])["route_id"], "b")

    def test_average_risk_then_time_break_ties(self):
        a = self._route("a", severe=0, high=10, avg=1.6, minutes=200)
        b = self._route("b", severe=0, high=10, avg=1.3, minutes=260)
        self.assertEqual(recommend_route([a, b])["route_id"], "b")

        c = self._route("c", severe=0, high=10, avg=1.3, minutes=240)
        self.assertEqual(recommend_route([b, c])["route_id"], "c")
        self.assertEqual(recommend_route([b, c])["ranking"], ["c", "b"])


class LoadRuleBoundaryTests(SimpleTestCase):
    def test_weight_thresholds_are_strictly_greater_than(self):
        # Exactly 30,000 lb in 45-54 mph wind is not over the limit.
        self.assertEqual(classify_checkpoint(45, 0, 0, 30000)["risk"], "Severe")
        self.assertEqual(classify_checkpoint(45, 0, 0, 30001)["risk"], "No Travel")
        # Exactly 40,000 lb in 35-44 mph wind is not over the limit.
        self.assertEqual(classify_checkpoint(35, 0, 0, 40000)["risk"], "High")
        self.assertEqual(classify_checkpoint(35, 0, 0, 40001)["risk"], "Severe")

    def test_wind_edges_with_heavy_load(self):
        self.assertEqual(classify_checkpoint(34.9, 0, 0, 80000)["risk"], "Moderate")
        self.assertEqual(classify_checkpoint(44.9, 0, 0, 80000)["risk"], "Severe")
        self.assertEqual(classify_checkpoint(54.9, 0, 0, 80000)["risk"], "No Travel")

    def test_worst_condition_wins(self):
        result = classify_checkpoint(10, 0.3, 2.5, 20000)
        self.assertEqual(result["risk"], "Severe")
        self.assertEqual(result["drivers"], ["snow"])
