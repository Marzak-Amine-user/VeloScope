"""Cross-check the production solver against exhaustive search on small graphs."""
import unittest
from itertools import product

import numpy as np

from app.core import match


def objective(pairs, distances):
    return -len(pairs), sum(distances[i, j] for i, j in pairs)


def brute_force(distances, radius):
    rows, cols = distances.shape
    for assignment in product(range(-1, cols), repeat=rows):
        pairs = [(i, j) for i, j in enumerate(assignment) if j >= 0]
        if len({j for _, j in pairs}) != len(pairs):
            continue
        if all(distances[i, j] <= radius for i, j in pairs):
            yield objective(pairs, distances)


class Assignment(unittest.TestCase):
    def test_exact_objective(self):
        rng = np.random.default_rng(42)
        for size in [(1, 3), (3, 1), (3, 3), (4, 3), (3, 4)]:
            for radius in (0, 3, 5, 10):
                for _ in range(5):
                    distances = rng.integers(0, 11, size=size)
                    solution = match(distances, radius)
                    self.assertEqual(
                        objective(solution, distances),
                        min(brute_force(distances, radius)),
                    )

    def test_priority_against_enumeration(self):
        rng = np.random.default_rng(2026)
        for _ in range(500):
            n, m = map(int, rng.integers(0, 5, 2))
            d = rng.integers(0, 10, (n, m))
            radius, cap = map(int, rng.integers(0, 7, 2))
            urgent = rng.integers(0, 2, n).tolist()

            def rank(pairs):
                return (-len(pairs), -sum(urgent[i] for i, _ in pairs),
                        sum(d[i, j] for i, j in pairs))

            best = (0, 0, 0)
            for cols in product(range(-1, m), repeat=n):
                pairs = [(i, j) for i, j in enumerate(cols) if j >= 0]
                if len(pairs) > cap or len(set(cols) - {-1}) != len(pairs):
                    continue
                if all(d[i, j] <= radius for i, j in pairs):
                    best = min(best, rank(pairs))
            self.assertEqual(rank(match(d, radius, cap, urgent)), best)

    def test_incomplete_priority(self):
        with self.assertRaises(ValueError):
            match(np.zeros((2, 1)), 10, priority=[True])
