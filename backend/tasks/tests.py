from django.test import TestCase

# Create your tests here.
from django.test import TestCase
from .scoring import score_tasks, detect_circular_dependencies
from datetime import datetime, timezone, timedelta

class ScoringTests(TestCase):
    def setUp(self):
        self.now = datetime(2025,11,28,0,0,0, tzinfo=timezone.utc)

    def test_basic_priority_ordering(self):
        tasks = [
            {"id":"A","title":"A","due_date":"2025-11-28T00:00:00Z","estimated_hours":1,"importance":5,"dependencies":[]},
            {"id":"B","title":"B","due_date":"2025-12-10T00:00:00Z","estimated_hours":10,"importance":10,"dependencies":[]},
            {"id":"C","title":"C","due_date":None,"estimated_hours":0.5,"importance":4,"dependencies":[]}
        ]
        out = score_tasks(tasks, now=self.now)
        self.assertTrue(len(out["results"])==3)
        # A (due today) should be above B despite B being more important
        self.assertEqual(out["results"][0]["id"], "A")

    def test_past_due_boost(self):
        tasks = [
            {"id":"X","title":"X","due_date":"2025-11-20T00:00:00Z","estimated_hours":3,"importance":5,"dependencies":[]},
            {"id":"Y","title":"Y","due_date":"2025-12-20T00:00:00Z","estimated_hours":1,"importance":6,"dependencies":[]},
        ]
        out = score_tasks(tasks, now=self.now)
        self.assertEqual(out["results"][0]["id"], "X")  # past-due prioritized

    def test_circular_detection(self):
        tasks = [
            {"id":"a","title":"a","dependencies":["b"]},
            {"id":"b","title":"b","dependencies":["c"]},
            {"id":"c","title":"c","dependencies":["a"]}
        ]
        cycles = detect_circular_dependencies(tasks)
        self.assertTrue(len(cycles) > 0)
