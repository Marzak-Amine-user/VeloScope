"""HTTP interface to immutable archive scenarios and fresh local collections."""

import json
from typing import Literal
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.inference import explain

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
    strategy: Literal["distance", "empty"] = "distance",
    budget: int | None = Query(None, ge=0, le=500),
):
    """Optimiser les transferts de l’archive. Rayon en mètres, budget en trajets."""
    graph = archive_graph()
    result = plan(*graph, radius, budget, strategy == "empty")
    return dict(
        radius=radius,
        strategy=strategy,
        budget=budget,
        time=REF.isoformat(),
        metres=sum(m["m"] for m in result["moves"]),
        **result,
    )


class Reading(BaseModel):
    """Relevé d’une station ouverte. L’horodatage doit contenir le fuseau."""

    model_config = ConfigDict(extra="forbid")
    bikes: int = Field(ge=0, le=500, strict=True)
    docks: int = Field(ge=0, le=500, strict=True)
    electric: int = Field(ge=0, le=500, strict=True)
    reported: AwareDatetime

    @model_validator(mode="after")
    def check_counts(self):
        if self.electric > self.bikes:
            raise ValueError("Le nombre de vélos électriques dépasse le stock")
        if self.bikes + self.docks == 0:
            raise ValueError("Le relevé ne comporte ni vélo ni place libre")
        return self


@app.post("/api/forecast")
def forecast(reading: Reading):
    """Risque à environ une heure et chemin suivi dans l’arbre de référence."""
    return explain(reading.bikes, reading.docks, reading.electric, reading.reported)


@app.get("/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="web", html=True), name="web")
