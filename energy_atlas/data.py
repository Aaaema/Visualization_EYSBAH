"""Load the prepared panel and the coastlines once."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def diamond(longitude: float, latitude: float, radius: float = 1.45) -> list[list[float]]:
    """A small marker for states that have no polygon at 1:110 million."""
    return [
        [round(longitude, 3), round(latitude + radius, 3)],
        [round(longitude + radius, 3), round(latitude, 3)],
        [round(longitude, 3), round(latitude - radius, 3)],
        [round(longitude - radius, 3), round(latitude, 3)],
        [round(longitude, 3), round(latitude + radius, 3)],
    ]


@lru_cache(maxsize=1)
def load_bundle() -> tuple[pd.DataFrame, dict, pd.DataFrame, dict]:
    frame = pd.read_csv(ROOT / "data" / "processed" / "country_year.csv")
    frame["has_source_mix"] = frame["has_source_mix"].astype(bool)
    polygons = json.loads((ROOT / "data" / "processed" / "polygons.json").read_text())
    centroids = pd.read_csv(ROOT / "data" / "reference" / "centroids.csv")
    report = json.loads((ROOT / "data" / "processed" / "preparation_report.json").read_text())

    rings: dict[str, list] = {record["iso"]: record["rings"] for record in polygons}
    centers = {row.iso_code: (float(row.lat), float(row.lon)) for row in centroids.itertuples(index=False)}
    for iso in sorted(set(frame["iso_code"]) - set(rings)):
        if iso in centers:
            latitude, longitude = centers[iso]
            rings[iso] = [diamond(longitude, latitude)]

    meta = (
        frame.sort_values("year")
        .groupby("iso_code", as_index=False)
        .agg(
            country=("country", "last"),
            region=("region", "last"),
            publishes_mix=("has_source_mix", "any"),
        )
    )
    return frame, rings, meta, report
