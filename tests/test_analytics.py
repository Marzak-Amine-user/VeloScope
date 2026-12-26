import unittest

import numpy as np
from fastapi.testclient import TestClient
from sklearn.metrics import average_precision_score

from app.api import app
from app.core import match
from app.evaluation import counts, reliability
from app.inference import boosted
from app.store import read
from app.train import samples
from tests.test_assignment import brute_force, objective


class TripBudget(unittest.TestCase):
    def test_exact_budget(self):
        rng = np.random.default_rng(26)
        for size in [(1, 4), (3, 3), (4, 2), (3, 4)]:
            for radius in [0, 3, 7, 10]:
                for _ in range(5):
                    dist = rng.integers(0, 11, size=size)
                    options = list(brute_force(dist, radius))
                    for cap in range(5):
                        solution = match(dist, radius, cap)
                        self.assertEqual(
                            objective(solution, dist),
                            min(x for x in options if -x[0] <= cap),
                        )

    def test_negative_budget(self):
        with self.assertRaises(ValueError):
            match(np.zeros((2, 1)), 1, -1)

    def test_custom_plan(self):
        with TestClient(app) as client:
            response = client.get("/api/plan?radius=1240&budget=12")
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(len(result["moves"]), 12)
            self.assertEqual(sum(m["m"] for m in result["moves"]), result["metres"])
            self.assertTrue(all(m["m"] <= 1240 for m in result["moves"]))
            self.assertEqual(client.get("/api/plan?budget=0").json()["moves"], [])

    def test_limits(self):
        with TestClient(app) as client:
            for query in ["budget=-1", "budget=501", "radius=10001", "radius=0"]:
                self.assertEqual(client.get("/api/plan?" + query).status_code, 422)


class Analytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read()
        cls.r = cls.data["metrics"]

    def test_exported_boosting(self):
        frame = samples()
        test = frame[frame.day >= 23]
        p = np.array([boosted(r.b, r.d, r.e, r.reported) for r in test.itertuples()])
        score = self.r["scores"]["boost"]
        self.assertAlmostEqual(((p - test.y) ** 2).mean(), score["brier"], 6)
        self.assertAlmostEqual(average_precision_score(test.y, p), score["ap"], 6)
        self.assertEqual(counts(test.y, p), self.r["diagnostics"]["boost"]["test"])

    def test_holdout_integrity(self):
        for d in self.r["diagnostics"].values():
            self.assertEqual(sum(x["n"] for x in d["calibration"]), self.r["sizes"][2])
            for v in d["test"].values():
                self.assertEqual(v["tp"] + v["fn"], self.r["events"])

    def test_history(self):
        rows = self.r["history"]
        self.assertEqual(sum(x["n"] for x in rows), sum(self.r["sizes"]))
        self.assertEqual(len(rows), len({(x["day"], x["hour"]) for x in rows}))
        self.assertTrue(all(0 <= x["events"] <= x["n"] for x in rows))

    def test_extreme_bins(self):
        bins = reliability([0, 1, 1], np.array([0., .1, 1.]))
        self.assertEqual([x["bin"] for x in bins], [0, 1, 9])

    def test_plans(self):
        for budget, plans in self.data["budgets"].items():
            for radius, p in plans.items():
                self.assertLessEqual(len(p["moves"]), int(budget))
                self.assertEqual(len(p["moves"]), min(
                    int(budget), len(self.data["plans"][radius]["moves"])
                ))
                self.assertEqual(len(p["unserved"]) + len(p["moves"]), p["targets"])
                self.assertLessEqual(set(p["isolated"]), set(p["unserved"]))
                self.assertTrue(all(m["m"] <= int(radius) for m in p["moves"]))

    def test_status(self):
        for station in self.data["stations"]:
            self.assertEqual(station["boost"] is None, station["risk"] is None)


class Reliability(unittest.TestCase):
    def test_paired_clusters(self):
        from app.evaluation import paired_brier

        y = np.array([0, 0, 1, 1])
        result = paired_brier([1, 1, 2, 2], y, 1 - y, y, draws=100)
        self.assertEqual(result["stations"], 2)
        self.assertEqual(result["interval"], [-1., -1.])
        self.assertEqual(result["delta"], -1.)

    def test_archive_cache(self):
        from app.api import archive_body

        archive_body.cache_clear()
        with TestClient(app) as client:
            response = client.get("/api/network", headers={"Accept-Encoding": "gzip"})
            self.assertEqual(response.headers["content-encoding"], "gzip")
            self.assertIn("max-age", response.headers["cache-control"])
            self.assertEqual(client.get("/api/network").json(), response.json())
            self.assertEqual(archive_body.cache_info().hits, 1)

    def test_live_not_cached(self):
        from unittest.mock import patch

        with TestClient(app) as client, patch("app.api.read", return_value={"mode": "live"}) as source:
            for _ in range(2):
                response = client.get("/api/network?live=true")
                self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(source.call_count, 2)


class Forecast(unittest.TestCase):
    reading = dict(bikes=2, docks=14, electric=0, reported="2026-12-25T18:00:08Z")

    def test_reference_station(self):
        with TestClient(app) as client:
            response = client.post("/api/forecast", json=self.reading)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertAlmostEqual(result["tree"], 0.27367, places=5)
            self.assertAlmostEqual(result["boost"], 0.2094, places=5)
            self.assertGreater(len(result["path"]), 0)
            for step in result["path"]:
                self.assertEqual(step["value"] <= step["threshold"], step["operator"] == "<=")

    def test_invalid_readings(self):
        with TestClient(app) as client:
            for bad in [dict(electric=3), dict(bikes=-1), dict(bikes=True),
                        dict(bikes=0, docks=0), dict(reported="2026-12-25T18:00:08")]:
                self.assertEqual(client.post("/api/forecast", json=self.reading | bad).status_code, 422)


class TieBreaking(unittest.TestCase):
    def test_equal_distance_keeps_input_order(self):
        from app.core import plan

        donors = [{"id": str(j)} for j in range(64)]
        targets = [{"id": "a"}, {"id": "b"}]
        distances = np.full((2, 64), 1000)
        distances[0, [7, 45]] = 10
        distances[1, 7] = 15
        result = plan(targets, donors, distances, 20)
        self.assertEqual((result["greedy"], result["greedy_m"]), (1, 10))
        self.assertEqual(len(result["moves"]), 2)
