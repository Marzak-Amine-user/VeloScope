from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from contextlib import closing

from app.store import connect, read
from app.core import candidates, clean, plan, REF
import json
from pathlib import Path
from functools import lru_cache

app = FastAPI(
    title="VeloScope",
    version="2.0",
    description="Simulation de disponibilité et de transferts Vélib’",
)


@app.get("/api/network")
def network(live: bool = False):
    """Instantané archivé ou dernière collecte locale avec risques et scénarios."""
    try:
        return read(live)
    except LookupError as err:
        raise HTTPException(404, str(err)) from err


@app.get("/api/history/{code}")
def history(code: str, limit: int = Query(48, ge=1, le=500)):
    """Historique horaire UTC des stocks bruts collectés localement."""
    with closing(connect()) as db:
        cursor = db.execute(
            "SELECT * FROM hourly WHERE code=? ORDER BY hour_utc DESC LIMIT ?",
            (code, limit),
        )
        return [dict(zip([c[0] for c in cursor.description], r)) for r in cursor]


@lru_cache(maxsize=1)
def archive_graph():
    stations, _ = clean(json.loads(Path("data/snapshot.json").read_bytes()), REF)
    return candidates(stations)


@app.get("/api/plan")
def simulate(radius: int = Query(1500, ge=1, le=10000),
             budget: int | None = Query(None, ge=0, le=500)):
    """Optimiser les transferts de l’archive. Rayon en mètres, budget en trajets."""
    graph = archive_graph()
    result = plan(*graph, radius, budget)
    return dict(radius=radius, budget=budget, time=REF.isoformat(),
                metres=sum(m["m"] for m in result["moves"]), **result)


@app.get("/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="web", html=True), name="web")
