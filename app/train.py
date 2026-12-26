"""Chronological evaluation. No station IDs or future measurements in X."""

import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
)
from sklearn.tree import DecisionTreeClassifier

FEATURES = ["b", "d", "e", "hour", "weekend"]


def samples():
    df = pd.read_parquet("data/panel.parquet").sort_values(["id", "reported"])
    future = df.groupby("id")[["reported", "at", "b"]].shift(-1)
    gap = (future.reported - df.reported).dt.total_seconds()
    day = df.reported.dt.floor("D")
    valid = (
        gap.between(3300, 3900)
        & (day == future.reported.dt.floor("D"))
        & (day == future["at"].dt.floor("D"))
        & (day.dt.day >= 14)
    )
    df = df.loc[valid].copy()
    local = df.reported.dt.tz_convert("Europe/Paris")
    df["hour"] = local.dt.hour
    df["weekend"] = (local.dt.weekday >= 5).astype(int)
    df["day"] = local.dt.tz_convert("UTC").dt.day
    df["y"] = (future.loc[valid, "b"] <= 1).astype(int)
    return df


def metrics(y, p):
    return {
        k: round(float(v), 6)
        for k, v in {
            "brier": brier_score_loss(y, p),
            "ap": average_precision_score(y, p),
            "precision": precision_score(y, p >= 0.5, zero_division=0),
            "recall": recall_score(y, p >= 0.5, zero_division=0),
        }.items()
    }


def fit():
    df = samples()
    train, val, test = df[df.day <= 20], df[df.day.between(21, 22)], df[df.day >= 23]
    result = {
        "sizes": [len(x) for x in (train, val, test)],
        "events": int(test.y.sum()),
    }
    models = {}
    for depth in (4, 6, 8, 10):
        clf = DecisionTreeClassifier(
            max_depth=depth, min_samples_leaf=300, random_state=42
        )
        clf.fit(train[FEATURES], train.y)
        models[depth] = (
            brier_score_loss(val.y, clf.predict_proba(val[FEATURES])[:, 1]),
            clf,
        )
    result["validation"] = {k: round(v[0], 7) for k, v in models.items()}
    best = min(models, key=lambda k: models[k][0])
    result["depth"] = best
    clf = models[best][1]
    pred = clf.predict_proba(test[FEATURES])[:, 1]
    rates = train.groupby("b").y.mean()
    naive = test.b.map(rates).fillna(train.y.mean()).to_numpy()
    result["scores"] = {
        "persistence": metrics(test.y, (test.b <= 1).astype(float)),
        "stock": metrics(test.y, naive),
        "tree": metrics(test.y, pred),
    }
    for day in [23, 24]:
        mask = test.day == day
        result[str(day)] = metrics(test.y[mask], pred[mask])
    result["thresholds"] = {}
    for cutoff in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        positive = pred >= cutoff
        true = int(test.y[positive].sum())
        result["thresholds"][str(round(100 * cutoff))] = dict(
            tp=true, fp=int(positive.sum()) - true, fn=int(test.y.sum()) - true
        )
    t = clf.tree_
    nodes = [
        [int(f), float(c), int(l), int(r), float(p[0, 1] / p.sum())]
        for f, c, l, r, p in zip(
            t.feature, t.threshold, t.children_left, t.children_right, t.value
        )
    ]
    Path("data/tree.json").write_text(json.dumps(nodes))
    Path("data/results.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    fit()
