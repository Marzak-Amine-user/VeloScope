"""Chronological evaluation. No station IDs or future measurements in X."""

import json
from pathlib import Path

import pandas as pd

from app.evaluation import challenger, diagnostics, paired_brier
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
    ensemble, stages, scores, exported = challenger(train, val, FEATURES)
    result["boost_validation"] = scores
    result["stages"] = stages

    def staged(frame):
        return next(p[:, 1] for n, p in enumerate(
            ensemble.staged_predict_proba(frame[FEATURES]), 1
        ) if n == stages)

    boost = staged(test)
    result["scores"]["boost"] = metrics(test.y, boost)
    result["paired"] = paired_brier(test.id, test.y, pred, boost)
    result["diagnostics"] = {
        "tree": diagnostics(val, test, clf.predict_proba(val[FEATURES])[:, 1], pred),
        "boost": diagnostics(val, test, staged(val), boost),
    }
    result["thresholds"] = result["diagnostics"]["tree"]["test"]
    result["by_day"] = [
        dict(day=day, n=int((test.day == day).sum()),
             tree=result[str(day)], boost=metrics(test.y[test.day == day], boost[test.day == day]))
        for day in [23, 24]
    ]
    # The two identifier systems do not match. Aggregate by hour, never join by name.
    result["history"] = [
        dict(day=int(day), hour=int(hour), n=len(group), events=int(group.y.sum()),
             low=int((group.b <= 1).sum()))
        for (day, hour), group in df.groupby(["day", "hour"])
    ]
    Path("data/boost.json").write_text(json.dumps(exported, separators=(",", ":")))
    t = clf.tree_
    nodes = [
        [int(f), float(c), int(l), int(r), float(p[0, 1] / p.sum())]
        for f, c, l, r, p in zip(
            t.feature, t.threshold, t.children_left, t.children_right, t.value
        )
    ]
    Path("data/tree.json").write_text(json.dumps(nodes))
    Path("data/results.json").write_text(json.dumps(result, indent=2))
    print(result["scores"], stages, scores)


if __name__ == "__main__":
    fit()
