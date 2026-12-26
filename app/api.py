"""HTTP interface to immutable archive scenarios and fresh local collections."""

import json
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from app.core import REF, candidates, clean, plan
from app.store import connect, read

app = FastAPI(
    title="VeloScope",
    version="2.0",
    description="Simulation de disponibilité et de transferts Vélib’",
)


app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)


@lru_cache(maxsize=1)
def archive_body():
    """Only immutable archive output is cached. Restart after a model rebuild."""
    return JSONResponse(read(False)).body


@app.get("/api/network")
def network(live: bool = False):
    """Instantané archivé ou dernière collecte locale avec risques et scénarios."""
    try:
        if live:
            return JSONResponse(read(True), headers={"Cache-Control": "no-store"})
        return Response(archive_body(), media_type="application/json",
                        headers={"Cache-Control": "public, max-age=300"})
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
def simulate(
    radius: int = Query(1500, ge=1, le=10000),
    budget: int | None = Query(None, ge=0, le=500),
):
    """Optimiser les transferts de l’archive. Rayon en mètres, budget en trajets."""
    graph = archive_graph()
    result = plan(*graph, radius, budget)
    return dict(
        radius=radius,
        budget=budget,
        time=REF.isoformat(),
        metres=sum(m["m"] for m in result["moves"]),
        **result,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="web", html=True), name="web")
