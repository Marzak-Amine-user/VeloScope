"""Append-only raw batches, transactional facts and reproducible replay."""

import gzip
from contextlib import closing
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from app.core import REF, clean, package

API = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/velib-disponibilite-en-temps-reel/exports/json"
DB = Path("local/stations.db")


def connect(path=DB):
    path.parent.mkdir(exist_ok=True, parents=True)
    conn = sqlite3.connect(path, timeout=20)
    conn.executescript(Path("app/schema.sql").read_text())
    return conn


def save(conn, raw, now, *, minimum_active=0):
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Format inconnu")
    stations, errors = clean(rows, now)
    if sum(s["status"] == "Active" for s in stations) < minimum_active:
        raise ValueError("Trop peu de stations actives distinctes, publication annulée")
    key = hashlib.sha256(raw).hexdigest()
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO batches VALUES(?,?,?,?)",
            (key, now.isoformat(), gzip.compress(raw), json.dumps(errors)),
        )
        before = conn.total_changes
        conn.executemany(
            "INSERT OR IGNORE INTO observations VALUES(?,?,?,?,?,?)",
            [(s["id"], s["time"], s["b"], s["d"], s["e"], key) for s in stations],
        )
        return conn.total_changes - before


def collect():
    for attempt in range(3):
        try:
            with urlopen(API, timeout=40) as r:
                raw = r.read()
                if raw.startswith(b"\x1f\x8b"):
                    raw = gzip.decompress(raw)
            now = datetime.now(timezone.utc)
            with closing(connect()) as db:
                n = save(db, raw, now, minimum_active=1000)
            print(now.isoformat(), n, "nouvelles observations", flush=True)
            return
        except (URLError, TimeoutError, ValueError) as err:
            if attempt == 2:
                raise
            print("Nouvel essai", err, flush=True)
            time.sleep(2**attempt)


def read(live=False):
    if live:
        with closing(connect()) as db:
            row = db.execute(
                "SELECT payload, fetched FROM batches ORDER BY fetched DESC LIMIT 1"
            ).fetchone()
        if not row:
            raise LookupError("Aucune collecte. Lancer python -m app.store")
        data = package(
            json.loads(gzip.decompress(row[0])), datetime.now(timezone.utc), "collecte"
        )
        data["fetched"] = row[1]
        return data
    return package(json.loads(Path("data/snapshot.json").read_bytes()), REF, "archive")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true")
    loop = parser.parse_args().loop
    while True:
        try:
            collect()
        except (URLError, TimeoutError, ValueError) as exc:
            if not loop:
                raise
            print("Collecte en échec", exc, flush=True)
        if not loop:
            break
        time.sleep(600)
