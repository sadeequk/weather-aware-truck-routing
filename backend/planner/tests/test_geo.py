from django.test import SimpleTestCase

from planner.services.geo import sample_miles


class SamplingTests(SimpleTestCase):
    def test_includes_origin_interval_and_destination(self):
        marks = sample_miles(62, 25)
        self.assertEqual(marks[0], 0.0)
        self.assertIn(25.0, marks)
        self.assertIn(50.0, marks)
        self.assertEqual(marks[-1], 62.0)

    def test_short_trip_keeps_endpoints(self):
        marks = sample_miles(8, 25)
        self.assertEqual(marks, [0.0, 8.0])
