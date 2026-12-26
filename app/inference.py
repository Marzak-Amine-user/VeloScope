"""Portable inference without loading scikit-learn or pickled estimators."""

import json
from math import exp
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
TREE = json.loads(Path("data/tree.json").read_text())
BOOST = json.loads(Path("data/boost.json").read_text())


def features(b, d, e, time):
    if time.tzinfo is None:
        raise ValueError("Fuseau horaire obligatoire")
    local = time.astimezone(PARIS)
    return [b, d, e, local.hour, int(local.weekday() >= 5)]


def leaf(tree, x):
    i = 0
    while tree[i][0] >= 0:
        feature, cutoff, left, right, _ = tree[i]
        i = left if x[feature] <= cutoff else right
    return tree[i][-1]


def predict(b, d, e, time):
    return leaf(TREE, features(b, d, e, time))


def boosted(b, d, e, time):
    x = features(b, d, e, time)
    logit = BOOST["base"] + sum(leaf(t, x) for t in BOOST["trees"])
    return 1 / (1 + exp(-logit))


def explain(b, d, e, time):
    """Trace one decision path in the reference tree, in input units."""
    names = ("bikes", "docks", "electric", "hour", "weekend")
    x = features(b, d, e, time)
    steps = []
    node = 0
    while TREE[node][0] >= 0:
        f, threshold, left, right, _ = TREE[node]
        smaller = x[f] <= threshold
        steps.append(dict(feature=names[f], value=x[f],
                          operator="<=" if smaller else ">", threshold=threshold))
        node = left if smaller else right
    return dict(tree=TREE[node][-1], boost=boosted(b, d, e, time), path=steps)
