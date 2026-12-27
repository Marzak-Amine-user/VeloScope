import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from app.api import app
from app.core import REF, clean, match, normalize, predict
from app.store import connect, read, save
from app.train import samples


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path("data/snapshot.json").read_bytes()
        cls.rows = json.loads(cls.raw)
        cls.row = next(r for r in cls.rows if r["stationcode"] == "48010")
        cls.p = read()

    def test_quality(self):
        self.assertEqual(len(self.p["stations"]), 1526)
        self.assertEqual(sum(r["risk"] is not None for r in self.p["stations"]), 1484)

    def test_invalid(self):
        good, bad = clean([{}, self.row, dict(self.row, ebike=-1), self.row], REF)
        self.assertEqual((len(good), len(bad)), (1, 3))

    def test_closed(self):
        self.assertIsNone(normalize(dict(self.row, is_returning="NON"), REF)["risk"])

    def test_capacity(self):
        self.assertEqual(
            normalize(dict(self.row, capacity=2), REF)["status"], "Anomalie"
        )

    def test_stale(self):
        self.assertIsNone(
            normalize(dict(self.row, duedate="2026-12-25T10:00:00Z"), REF)["risk"]
        )

    def test_future(self):
        self.assertIsNone(
            normalize(dict(self.row, duedate="2027-01-01T10:00:00Z"), REF)["risk"]
        )

    def test_naive_time(self):
        with self.assertRaises(ValueError):
            normalize(dict(self.row, duedate="2026-12-25T18:00:00"), REF)

    def test_idempotence_and_sql(self):
        with tempfile.TemporaryDirectory() as d:
            db = connect(Path(d) / "base.db")
            try:
                self.assertEqual(save(db, self.raw, REF), 1526)
                self.assertEqual(save(db, self.raw, REF), 0)
                self.assertEqual(
                    db.execute("SELECT SUM(samples) FROM hourly").fetchone()[0], 1526
                )
                self.assertEqual(
                    db.execute("SELECT count(*) FROM batches").fetchone()[0], 1
                )
            finally:
                db.close()

    def test_assignment_trap(self):
        self.assertEqual(match(np.array([[2, 3], [3, 9]]), 4), [(0, 1), (1, 0)])

    def test_shortest(self):
        self.assertEqual(match(np.array([[2, 4], [4, 2]]), 4), [(0, 0), (1, 1)])

    def test_empty(self):
        for shape in [(0, 0), (2, 0), (0, 3)]:
            self.assertEqual(match(np.empty(shape), 10), [])

    def test_constraints(self):
        idx = {s["id"]: s for s in self.p["stations"]}
        last = 0
        for radius, p in self.p["plans"].items():
            used = set()
            self.assertGreaterEqual(len(p["moves"]), max(last, p["greedy"]))
            last = len(p["moves"])
            for m in p["moves"]:
                a, b = idx[m["src"]], idx[m["dst"]]
                self.assertTrue(a["b"] >= max(10, 0.6 * a["c"]) and a["risk"] < 0.1)
                self.assertTrue(
                    b["b"] <= 1 and b["d"] >= m["qty"] and b["risk"] is not None
                )
                self.assertLessEqual(m["m"], int(radius))
                used.update([a["id"], b["id"]])
            self.assertEqual(len(used), 2 * last)

    def test_api(self):
        client = TestClient(app)
        self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(client.get("/api/network").json()["plans"], self.p["plans"])
        self.assertEqual(client.get("/api/history/123?limit=-1").status_code, 422)
        with patch("app.api.read", side_effect=LookupError("Absent")):
            self.assertEqual(client.get("/api/network?live=true").status_code, 404)

    def test_portable(self):
        html = Path("VeloScope.html").read_text(encoding="utf8")
        self.assertIn("window.offline=", html)
        self.assertIn("<style>", html)
        self.assertNotIn("<script src=", html)

    def test_exported_predictions(self):
        df = samples()
        test = df[df.day >= 23]
        self.assertEqual(len(test), self.p["metrics"]["sizes"][2])
        risk = np.array([predict(r.b, r.d, r.e, r.reported) for r in test.itertuples()])
        self.assertAlmostEqual(
            ((risk - test.y) ** 2).mean(),
            self.p["metrics"]["scores"]["tree"]["brier"],
            6,
        )
        self.assertEqual(int(((risk >= 0.5) & (test.y == 1)).sum()), 1291)


class Publication(unittest.TestCase):
    def test_reject_duplicate_batch_before_write(self):
        raw = Path("data/snapshot.json").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            db = connect(Path(tmp) / "test.db")
            self.addCleanup(db.close)
            save(db, raw, REF, minimum_active=1000)
            before = db.total_changes
            with self.assertRaisesRegex(ValueError, "distinctes"):
                save(db, json.dumps([json.loads(raw)[0]] * 1001).encode(),
                     REF, minimum_active=1000)
            self.assertEqual(db.total_changes, before)

    def test_policy_api(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/plan?strategy=unknown").status_code, 422)
            for strategy, empty, metres in [("distance", 7, 9374), ("empty", 25, 16121)]:
                plan = client.get("/api/plan?budget=25&strategy=" + strategy).json()
                self.assertEqual(len(plan["moves"]), 25)
                self.assertEqual((plan["empty_served"], plan["metres"]), (empty, metres))

    def test_both_policies_on_every_scenario(self):
        data = read()
        for cap, plans in data["priority_plans"].items():
            base = data["plans"] if cap == "all" else data["budgets"][cap]
            for r, p in plans.items():
                self.assertEqual(len(p["moves"]), len(base[r]["moves"]))
                self.assertGreaterEqual(p["empty_served"], base[r]["empty_served"])
                self.assertGreaterEqual(sum(m["m"] for m in p["moves"]),
                                        sum(m["m"] for m in base[r]["moves"]))
