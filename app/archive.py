"""Rebuild the reduced panel from the checksummed public source."""

import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

REV = "f55c0a41597a7f76b99576befd05026265bfc949"
BASE = "https://huggingface.co/datasets/Alexperiments/velib-station-archive/resolve/"
COLS = [
    "station_id",
    "collected_at",
    "last_reported",
    "num_bikes_available",
    "num_docks_available",
    "num_electrical_bikes_available",
    "is_installed",
    "is_renting",
    "is_returning",
]


def sample(path):
    frame = pd.read_parquet(path, columns=COLS)
    frame.columns = ["id", "at", "reported", "b", "d", "e", "installed", "rent", "back"]
    df = frame.drop_duplicates(["id", "reported"]).copy()
    age = (df["at"] - df.reported).dt.total_seconds()
    ok = (
        df["installed"]
        & df.rent
        & df.back
        & age.between(0, 900)
        & (df.b >= df.e)
        & (df.e >= 0)
        & (df.d >= 0)
    )
    return df.loc[ok, ["id", "reported", "at", "b", "d", "e"]]


def rebuild(cache=Path("local")):
    cache.mkdir(exist_ok=True)
    parts = []
    for day in range(14, 25):
        manifest = json.loads(Path(f"data/manifests/{day}.man").read_text())
        path = cache / f"{day}.pq"
        if not path.exists():
            urlretrieve(BASE + REV + "/" + manifest["parquet_key"], path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["sha256"]:
            raise ValueError(f"Checksum failed for {path}")
        parts.append(sample(path))
        print(day, len(parts[-1]), flush=True)
    pd.concat(parts, ignore_index=True).sort_values("at").drop_duplicates(
        ["id", "reported"]
    ).to_parquet("data/panel.parquet", compression="zstd", index=False)


if __name__ == "__main__":
    rebuild()
