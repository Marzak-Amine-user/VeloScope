"""Pure transformation and capacity-constrained assignment."""

import json
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from app.inference import TREE, BOOST, predict, boosted

REF = datetime.fromisoformat("2026-12-25T18:14:00+00:00")


def normalize(row, now):
    code = str(row["stationcode"]).strip()
    if (
        not code.isascii() or not code.isdigit()
        or not isinstance(row["name"], str)
        or not row["name"].strip()
    ):
        raise ValueError("identité")
    ts = datetime.fromisoformat(row["duedate"])
    if ts.tzinfo is None:
        raise ValueError("fuseau manquant")
    age = (now - ts).total_seconds()
    geo = row["coordonnees_geo"]
    lat, lon = float(geo["lat"]), float(geo["lon"])
    if not (48 < lat < 50 and 1 < lon < 4):
        raise ValueError("coordonnées")
    b, d, c, e, m = [
        row[k]
        for k in (
            "numbikesavailable",
            "numdocksavailable",
            "capacity",
            "ebike",
            "mechanical",
        )
    ]
    flags = [row[k] for k in ("is_installed", "is_renting", "is_returning")]
    if not all(type(x) is int and x >= 0 for x in (b, d, c, e, m)):
        raise ValueError("compteurs")
    if not all(x in ("OUI", "NON") for x in flags):
        raise ValueError("statut")
    if "NON" in flags:
        status = "Fermée"
    elif b + d > c or b != m + e or c == 0 or age < 0:
        status = "Anomalie"
    elif age > 1800:
        status = "Ancienne"
    else:
        status = "Active"
    return dict(
        id=code,
        name=row["name"],
        city=str(row["nom_arrondissement_communes"]),
        lat=lat,
        lon=lon,
        b=b,
        d=d,
        c=c,
        e=e,
        m=m,
        status=status,
        time=ts.astimezone(timezone.utc).isoformat(),
        boost=round(boosted(b, d, e, ts), 5) if status == "Active" else None,
        risk=round(predict(b, d, e, ts), 5) if status == "Active" else None,
    )


def clean(rows, now):
    stations, errors, seen = [], [], set()
    for pos, row in enumerate(rows):
        try:
            s = normalize(row, now)
            if s["id"] in seen:
                raise ValueError("doublon")
            seen.add(s["id"])
            stations.append(s)
        except (KeyError, ValueError, TypeError, OverflowError) as err:
            errors.append([pos, str(err)])
    if not stations:
        raise ValueError("Aucune station lisible")
    return stations, errors


def metres(a, b):
    lat1, lat2 = radians(a["lat"]), radians(b["lat"])
    h = (
        sin((lat1 - lat2) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(radians(a["lon"] - b["lon"]) / 2) ** 2
    )
    return round(12742000 * asin(sqrt(h)))


def match(distance, limit, budget=None, priority=None):
    """Maximise coverage, then priority coverage, then minimise metres."""
    n, m = distance.shape
    if budget is not None and budget < 0:
        raise ValueError("Negative trip budget")
    # One missed priority outweighs the greatest possible distance saving.
    surcharge = np.zeros((n, 1), dtype=np.int64)
    weight = 0
    if priority is not None:
        flags = np.asarray(priority, dtype=bool)
        if flags.shape != (n,):
            raise ValueError("Expected one priority flag per destination")
        weight = n * limit + 1
        surcharge = (~flags[:, None]) * weight
    penalty = (n + 1) * (weight + limit + 2)
    cost = np.full((n, m + n), penalty, dtype=np.int64)
    cost[:, :m] = np.where(distance <= limit, distance + 1 + surcharge, 2 * penalty)
    # Free dummy assignments consume n-budget rows before any positive cost.
    # Paid dummies absorb infeasible demand. One costs more than all real trips.
    if budget is not None and budget < n:
        cost[:, m:m + n - budget] = 0
    i, j = linear_sum_assignment(cost)
    return [(int(a), int(b)) for a, b in zip(i, j) if b < m]


def candidates(stations):
    """Compute each distance once, independently of the scenario radius."""
    active = [s for s in stations if s["risk"] is not None]
    supply = [
        s for s in active if s["b"] >= 10 and s["b"] >= 0.6 * s["c"] and s["risk"] < 0.1
    ]
    demand = sorted(
        [s for s in active if s["b"] <= 1 and s["d"] >= 3], key=lambda s: -s["risk"]
    )
    dist = np.array(
        [[metres(a, b) for b in supply] for a in demand], dtype=int
    ).reshape(len(demand), len(supply))
    return demand, supply, dist


def plan(demand, supply, dist, limit, budget=None, empty_first=False):
    empty = [s.get("b") == 0 for s in demand]
    pairs = match(dist, limit, budget, empty if empty_first else None)
    greedy, used = [], set()
    for i in range(len(demand)):
        if len(greedy) == budget:
            break
        # Keep the archive order for equal distances on every CPU.
        for j in np.argsort(dist[i], kind="stable"):
            if dist[i, j] > limit:
                break
            if j not in used:
                used.add(j)
                greedy.append(int(dist[i, j]))
                break
    served = {i for i, _ in pairs}
    isolated = [s["id"] for i, s in enumerate(demand) if not (dist[i] <= limit).any()]
    return dict(
        empty_served=sum(empty[i] for i in served),
        empty_total=sum(empty),
        isolated=isolated,
        unserved=[s["id"] for i, s in enumerate(demand) if i not in served],
        targets=len(demand),
        donors=len(supply),
        greedy=len(greedy),
        greedy_m=sum(greedy),
        moves=[
            dict(src=supply[j]["id"], dst=demand[i]["id"], m=int(dist[i, j]), qty=3)
            for i, j in pairs
        ],
    )


def package(rows, now, mode):
    stations, errors = clean(rows, now)
    graph = candidates(stations)
    radii = (500, 1000, 1500, 2000, 3000)
    caps = (10, 25, 50)
    return dict(
        time=now.isoformat(),
        mode=mode,
        stations=stations,
        errors=errors,
        priority_plans={
            str(b or "all"): {str(k): plan(*graph, k, b, True) for k in radii}
            for b in (*caps, None)
        },
        budgets={
            str(b): {str(k): plan(*graph, k, b) for k in radii}
            for b in caps
        },
        plans={str(k): plan(*graph, k) for k in radii},
        models=dict(tree=TREE, boost=BOOST),
        metrics=json.loads(Path("data/results.json").read_text()),
    )
