from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from planner.services.planner import _departure_offset, validate_departure
from planner.services.weather import (
    ForecastWindowError,
    forecast_days_needed,
    weather_at,
)

NOW = datetime(2026, 12, 19, 15, 30, tzinfo=timezone.utc)


def _forecast(hours: int) -> dict:
    start = NOW.replace(hour=0, minute=0)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00") for i in range(hours)]
    return {
        "times": times,
        "wind_mph": [float(i) for i in range(hours)],
        "gust_mph": [0.0] * hours,
        "rain_in_hr": [0.0] * hours,
        "snow_in_hr": [0.0] * hours,
    }


class ForecastWindowTests(SimpleTestCase):
    def test_picks_the_hour_nearest_the_eta(self):
        sample = weather_at(_forecast(72), NOW.replace(hour=5, minute=20))
        self.assertEqual(sample["wind_mph"], 5.0)

    def test_eta_outside_forecast_raises_instead_of_clamping(self):
        with self.assertRaises(ForecastWindowError):
            weather_at(_forecast(72), NOW + timedelta(days=4))

    def test_days_needed_covers_the_last_eta(self):
        self.assertEqual(forecast_days_needed(NOW, NOW + timedelta(hours=1)), 1)
        self.assertEqual(forecast_days_needed(NOW, NOW + timedelta(hours=48)), 3)
        self.assertEqual(forecast_days_needed(NOW, NOW + timedelta(days=30)), 16)

    def test_departure_limits(self):
        validate_departure(NOW, NOW)
        validate_departure(NOW + timedelta(days=6), NOW)
        with self.assertRaises(ValueError):
            validate_departure(NOW - timedelta(hours=2), NOW)
        with self.assertRaises(ValueError):
            validate_departure(NOW + timedelta(days=8), NOW)

    def test_departure_offset_on_slider(self):
        anchor = NOW.replace(minute=0)
        self.assertEqual(_departure_offset(anchor, anchor + timedelta(hours=6)), 6)
        self.assertEqual(_departure_offset(anchor, anchor - timedelta(minutes=20)), 0)
        self.assertIsNone(_departure_offset(anchor, anchor + timedelta(hours=60)))
