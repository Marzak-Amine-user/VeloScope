"""Out-of-time diagnostics. Threshold tuning only sees validation labels."""

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import brier_score_loss


def counts(y, p):
    actual = np.asarray(y, dtype=bool)
    result = {}
    for cutoff in range(10, 100, 10):
        alert = p >= cutoff / 100
        result[str(cutoff)] = {
            "tp": int((alert & actual).sum()),
            "fp": int((alert & ~actual).sum()),
            "fn": int((~alert & actual).sum()),
        }
    return result


def reliability(y, p):
    """Include p=1 in the last bin. Empty bins have no empirical rate."""
    groups = np.minimum((p * 10).astype(int), 9)
    rows = []
    for i in range(10):
        mask = groups == i
        if mask.any():
            rows.append(dict(bin=i, n=int(mask.sum()),
                             predicted=round(float(p[mask].mean()), 6),
                             observed=round(float(np.asarray(y)[mask].mean()), 6)))
    return rows


def challenger(train, val, features):
    model = GradientBoostingClassifier(n_estimators=80, min_samples_leaf=150,
                                       max_depth=3, random_state=42)
    model.fit(train[features], train.y)
    scores = {
        str(k): round(float(brier_score_loss(val.y, prob[:, 1])), 7)
        for k, prob in enumerate(model.staged_predict_proba(val[features]), 1)
        if k % 20 == 0
    }
    best = int(min(scores, key=scores.get))
    # Keep a portable additive model. Leaves are log-odds increments.
    trees = []
    for estimator, in model.estimators_[:best]:
        tree = estimator.tree_
        trees.append([
            [int(f), float(c), int(left), int(right), round(float(v) * model.learning_rate, 12)]
            for f, c, left, right, v in zip(
                tree.feature, tree.threshold, tree.children_left, tree.children_right,
                tree.value.ravel()
            )
        ])
    prior = float(train.y.mean())
    exported = dict(base=round(float(np.log(prior / (1 - prior))), 12), trees=trees)
    return model, best, scores, exported


def diagnostics(val, test, pv, pt):
    return dict(validation=counts(val.y, pv), test=counts(test.y, pt),
                calibration=reliability(test.y, pt))


def paired_brier(stations, y, baseline, alternative, draws=2000):
    """Resample station clusters, keeping paired errors and repeated hours together."""
    _, group = np.unique(stations, return_inverse=True)
    truth = np.asarray(y, dtype=float)
    loss = (alternative - truth) ** 2 - (baseline - truth) ** 2
    sizes = np.bincount(group)
    totals = np.bincount(group, weights=loss)
    rng = np.random.default_rng(42)
    deltas = []
    for _ in range(draws):
        sample = rng.integers(len(sizes), size=len(sizes))
        deltas.append(totals[sample].sum() / sizes[sample].sum())
    return {
        "stations": len(sizes),
        "draws": draws,
        "delta": round(float(loss.mean()), 8),
        "interval": np.quantile(deltas, [0.025, 0.975]).round(8).tolist(),
    }
