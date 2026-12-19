from django.test import SimpleTestCase

from planner.services.geo import sample_miles
from planner.services.planner import _segment_miles


class SegmentMilesTests(SimpleTestCase):
    def test_segment_miles_cover_the_full_trip(self):
        marks = sample_miles(62, 25)
        total = sum(_segment_miles(marks, i) for i in range(len(marks)))
        self.assertAlmostEqual(total, 62.0, places=4)


class GridKeyTests(SimpleTestCase):
    def test_nearby_points_share_a_forecast_cell(self):
        from planner.services.planner import grid_key

        self.assertEqual(grid_key(41.8812, -87.6298), grid_key(41.8999, -87.6401))
        self.assertEqual(grid_key(41.8812, -87.6298), (41.9, -87.6))
        self.assertNotEqual(grid_key(41.80, -87.6), grid_key(41.96, -87.6))
