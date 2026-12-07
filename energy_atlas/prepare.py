"""Clean the Our World in Data energy table into a country-year panel.

Run from the project folder:

    python -m energy_atlas.prepare

The raw file shipped in ``data/raw`` is used as-is. Pass ``--refresh`` to
download a newer copy from Our World in Data's GitHub repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from energy_atlas.constants import (
    CONSUMPTION_COLUMNS,
    SHARE_COLUMNS,
    YEAR_MAX,
    YEAR_MIN,
)
from energy_atlas.metrics import assign_income_band, six_region

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "owid-energy-data.csv"
REGION_PATH = ROOT / "data" / "reference" / "unsd-m49.csv"
GEOJSON_PATH = ROOT / "data" / "reference" / "ne_110m_admin_0_countries.geojson"
CENTROID_PATH = ROOT / "data" / "reference" / "centroids.csv"
PROCESSED = ROOT / "data" / "processed"
RAW_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"

KEEP_COLUMNS = [
    "country",
    "year",
    "iso_code",
    "population",
    "gdp",
    "primary_energy_consumption",
    "energy_per_capita",
    "energy_per_gdp",
    "electricity_generation",
    "carbon_intensity_elec",
    "fossil_fuel_consumption",
    "renewables_consumption",
    "low_carbon_consumption",
    "fossil_share_energy",
    "renewables_share_energy",
    "low_carbon_share_energy",
    "fossil_share_elec",
    "renewables_share_elec",
    "coal_share_elec",
    "gas_share_elec",
    "nuclear_share_elec",
    "hydro_share_elec",
    "solar_share_elec",
    "wind_share_elec",
    "low_carbon_share_elec",
    *CONSUMPTION_COLUMNS.values(),
    *SHARE_COLUMNS.values(),
]

# OWID's name for a few territories differs from the ISO English short name.
# The iso code is the join key; this only fills a region when M.49 has no row.
REGION_OVERRIDES = {
    "TWN": ("Asia", "Eastern Asia", "Asia"),
    "XKX": ("Europe", "Southern Europe", "Europe"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_raw(path: Path) -> None:
    import urllib.request

    path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(RAW_URL, path)


def feature_iso(properties: dict) -> str | None:
    for key in ("ISO_A3", "ISO_A3_EH", "ADM0_A3"):
        value = properties.get(key)
        if isinstance(value, str) and len(value) == 3 and value.isalpha():
            return value
    return None


def split_dateline(ring: list[list[float]]) -> list[list[list[float]]]:
    """Split a ring that jumps across the antimeridian so it is not drawn as a stripe."""
    if len(ring) < 4:
        return []
    parts: list[list[list[float]]] = []
    current = [ring[0]]
    for previous, point in zip(ring, ring[1:]):
        if abs(point[0] - previous[0]) > 180:
            if len(current) >= 4:
                parts.append(current)
            current = [point]
        else:
            current.append(point)
    if len(current) >= 4:
        parts.append(current)
    return parts


def iter_exteriors(geometry: dict):
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if geometry_type == "Polygon":
        polygons = [coordinates]
    elif geometry_type == "MultiPolygon":
        polygons = coordinates
    else:
        return
    for polygon in polygons:
        if not polygon:
            continue
        exterior = [
            [round(float(point[0]), 3), round(float(point[1]), 3)]
            for point in polygon[0]
            if len(point) >= 2
        ]
        yield from split_dateline(exterior)


def build_polygons(geojson_path: Path) -> dict[str, list]:
    payload = json.loads(geojson_path.read_text())
    polygons: dict[str, list] = {}
    for feature in payload.get("features", []):
        iso = feature_iso(feature.get("properties") or {})
        if iso is None or iso == "ATA":
            continue
        rings = list(iter_exteriors(feature.get("geometry") or {}))
        if not rings:
            continue
        polygons.setdefault(iso, []).extend(rings)
    return polygons


def load_regions(path: Path) -> pd.DataFrame:
    regions = pd.read_csv(path, dtype=str, keep_default_na=False)
    regions = regions.rename(
        columns={
            "alpha-3": "iso_code",
            "region": "un_region",
            "sub-region": "un_subregion",
        }
    )
    regions = regions[["iso_code", "un_region", "un_subregion"]]
    regions = regions[regions["iso_code"].str.len() == 3].copy()
    regions["un_region"] = regions["un_region"].replace("", pd.NA)
    regions["un_subregion"] = regions["un_subregion"].replace("", pd.NA)
    for iso, (region, subregion, _atlas_region) in REGION_OVERRIDES.items():
        matches = regions["iso_code"].eq(iso)
        if not matches.any():
            regions = pd.concat(
                [regions, pd.DataFrame([{"iso_code": iso, "un_region": region, "un_subregion": subregion}])],
                ignore_index=True,
            )
            continue
        blank = matches & regions["un_region"].isna()
        regions.loc[blank, "un_region"] = region
        regions.loc[blank, "un_subregion"] = subregion
    return regions.drop_duplicates("iso_code", keep="first")


def clean_country_table(raw: pd.DataFrame, regions: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Turn the OWID extract into a country-year panel.

    Aggregates (World, Europe, income groups, historical states) have no ISO
    code and are removed. Source shares are never filled: a missing mix stays
    missing, because a zero would claim the country published a breakdown.
    """
    notes = {
        "raw_rows": int(len(raw)),
        "raw_entities": int(raw["country"].nunique()) if "country" in raw else 0,
    }
    frame = raw.copy()
    frame["iso_code"] = frame["iso_code"].astype("string")
    has_iso = frame["iso_code"].notna() & frame["iso_code"].str.fullmatch(r"[A-Z]{3}")
    notes["rows_without_iso"] = int((~has_iso).sum())
    frame = frame.loc[has_iso].copy()

    frame["year"] = pd.to_numeric(frame["year"], errors="coerce")
    frame = frame.dropna(subset=["year"])
    frame["year"] = frame["year"].astype(int)
    before_window = len(frame)
    frame = frame[frame["year"].between(YEAR_MIN, YEAR_MAX)].copy()
    notes["rows_outside_window"] = int(before_window - len(frame))

    numeric_columns = [column for column in frame.columns if column not in {"country", "iso_code"}]
    for column in numeric_columns:
        if column == "year":
            continue
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    # A published source mix is the Energy Institute breakdown. All nine shares
    # are present together; partial rows are treated as no mix.
    share_columns = list(SHARE_COLUMNS.values())
    frame["has_source_mix"] = frame[share_columns].notna().all(axis=1)

    consumption_columns = list(CONSUMPTION_COLUMNS.values())
    missing_consumption = int(
        frame.loc[frame["has_source_mix"], consumption_columns].isna().sum().sum()
    )
    notes["missing_consumption_cells_inside_mix"] = missing_consumption
    # Inside a published mix, a blank consumption cell is a zero that the
    # share table has already accounted for. Outside a mix, blanks stay blank.
    mix_index = frame.index[frame["has_source_mix"]]
    frame.loc[mix_index, consumption_columns] = frame.loc[mix_index, consumption_columns].fillna(0)

    share_sum = frame.loc[frame["has_source_mix"], share_columns].sum(axis=1)
    bad_share = share_sum.sub(100).abs() > 1
    notes["mix_rows_shares_not_near_100"] = int(bad_share.sum())
    if bad_share.any():
        frame.loc[share_sum.index[bad_share], "has_source_mix"] = False

    frame["gdp_per_capita"] = np.nan
    valid_gdp = frame["gdp"].gt(0) & frame["population"].gt(0)
    frame.loc[valid_gdp, "gdp_per_capita"] = frame.loc[valid_gdp, "gdp"] / frame.loc[valid_gdp, "population"]

    calculated_epc = frame["primary_energy_consumption"] * 1e9 / frame["population"]
    can_fill_epc = frame["energy_per_capita"].isna() & calculated_epc.notna() & frame["population"].gt(0)
    notes["energy_per_capita_filled"] = int(can_fill_epc.sum())
    frame.loc[can_fill_epc, "energy_per_capita"] = calculated_epc.loc[can_fill_epc]

    both_shares = frame["renewables_share_elec"].notna() & frame["renewables_share_energy"].notna()
    frame["renewables_gap"] = np.nan
    frame.loc[both_shares, "renewables_gap"] = (
        frame.loc[both_shares, "renewables_share_elec"] - frame.loc[both_shares, "renewables_share_energy"]
    )

    frame = frame.merge(regions, on="iso_code", how="left")
    for iso, (un_region, un_subregion, _) in REGION_OVERRIDES.items():
        mask = frame["iso_code"].eq(iso) & frame["un_region"].isna()
        frame.loc[mask, "un_region"] = un_region
        frame.loc[mask, "un_subregion"] = un_subregion
    frame["region"] = [
        six_region(region, subregion)
        for region, subregion in zip(frame["un_region"], frame["un_subregion"])
    ]
    missing_region = frame["region"].isna()
    notes["rows_missing_region"] = int(missing_region.sum())
    frame = frame.loc[~missing_region].copy()
    frame["income_band"] = assign_income_band(frame["gdp_per_capita"])

    # Drop territories that never report either energy system in the window.
    grouped = frame.groupby("iso_code")[["primary_energy_consumption", "electricity_generation"]]
    coverage = grouped.apply(lambda group: bool(group.notna().to_numpy().any()), include_groups=False)
    keep_iso = set(coverage[coverage].index)
    notes["countries_with_no_energy"] = int((~coverage).sum())
    frame = frame[frame["iso_code"].isin(keep_iso)].copy()

    frame["country"] = frame["country"].str.strip()
    snapshot = frame[frame["year"] == 2022]
    mix_twh = float(snapshot.loc[snapshot["has_source_mix"], "primary_energy_consumption"].sum())
    all_twh = float(snapshot["primary_energy_consumption"].sum(min_count=1))
    notes["primary_twh_2022"] = round(all_twh, 1)
    notes["mix_primary_twh_2022"] = round(mix_twh, 1)
    notes["mix_share_of_summed_primary_2022"] = round(100 * mix_twh / all_twh, 1) if all_twh else None
    notes["country_rows"] = int(len(frame))
    notes["countries"] = int(frame["iso_code"].nunique())
    notes["mix_countries"] = int(frame.loc[frame["has_source_mix"], "iso_code"].nunique())
    notes["year_min"] = int(frame["year"].min())
    notes["year_max"] = int(frame["year"].max())
    gdp_years = frame.loc[frame["gdp_per_capita"].notna(), "year"]
    notes["gdp_year_max"] = int(gdp_years.max()) if len(gdp_years) else None
    return frame.sort_values(["country", "year"]).reset_index(drop=True), notes


def _round(frame: pd.DataFrame) -> pd.DataFrame:
    three = [
        *CONSUMPTION_COLUMNS.values(),
        *SHARE_COLUMNS.values(),
        "primary_energy_consumption",
        "fossil_fuel_consumption",
        "renewables_consumption",
        "low_carbon_consumption",
        "electricity_generation",
        "fossil_share_energy",
        "renewables_share_energy",
        "low_carbon_share_energy",
        "fossil_share_elec",
        "renewables_share_elec",
        "coal_share_elec",
        "gas_share_elec",
        "nuclear_share_elec",
        "hydro_share_elec",
        "solar_share_elec",
        "wind_share_elec",
        "low_carbon_share_elec",
        "renewables_gap",
        "energy_per_gdp",
    ]
    for column in three:
        if column in frame:
            frame[column] = frame[column].round(3)
    frame["carbon_intensity_elec"] = frame["carbon_intensity_elec"].round(2)
    frame["energy_per_capita"] = frame["energy_per_capita"].round(1)
    frame["gdp_per_capita"] = frame["gdp_per_capita"].round(1)
    frame["population"] = frame["population"].round(0)
    frame["gdp"] = frame["gdp"].round(0)
    return frame


def prepare(raw_path: Path = RAW_PATH) -> dict:
    raw = pd.read_csv(raw_path, usecols=lambda column: column in set(KEEP_COLUMNS))
    missing = sorted(set(KEEP_COLUMNS) - set(raw.columns))
    if missing:
        raise SystemExit(f"Raw energy file is missing columns: {', '.join(missing)}")
    regions = load_regions(REGION_PATH)
    frame, notes = clean_country_table(raw, regions)
    frame = _round(frame)

    polygons = build_polygons(GEOJSON_PATH)
    centroids = pd.read_csv(CENTROID_PATH)
    centroid_map = {
        row.iso_code: (float(row.lat), float(row.lon))
        for row in centroids.itertuples(index=False)
    }
    mix_isos = set(frame.loc[frame["has_source_mix"], "iso_code"])
    missing_geometry = sorted(
        iso for iso in mix_isos if iso not in polygons and iso not in centroid_map
    )
    if missing_geometry:
        raise SystemExit(
            "Source-mix countries without a coastline or a centroid: " + ", ".join(missing_geometry)
        )
    notes["mix_countries_without_polygon"] = sorted(iso for iso in mix_isos if iso not in polygons)
    notes["polygon_countries"] = len(polygons)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    frame.to_csv(PROCESSED / "country_year.csv", index=False)
    polygon_records = [{"iso": iso, "rings": rings} for iso, rings in sorted(polygons.items())]
    (PROCESSED / "polygons.json").write_text(json.dumps(polygon_records, separators=(",", ":")))

    report = {
        "source": "Our World in Data energy dataset",
        "source_url": "https://ourworldindata.org/energy",
        "download_url": RAW_URL,
        "codebook": "data/reference/owid-energy-codebook.csv",
        "regions": "UN M.49, via the ISO-3166 regional codes table in data/reference/unsd-m49.csv",
        "coastlines": "Natural Earth 1:110m admin-0 countries (public domain)",
        "centroids": "Natural Earth 1:50m geographic centers, for states with no 1:110m polygon",
        "raw_sha256": sha256(raw_path),
        "window": [YEAR_MIN, YEAR_MAX],
        **notes,
        "rules": [
            "Keep rows with an ISO 3166-1 alpha-3 code. Aggregates such as World, Europe, income groups, and historical states (USSR, Yugoslavia) have no country code and are excluded.",
            f"Keep the years {YEAR_MIN}–{YEAR_MAX}. A full source mix exists for a stable set of countries across this window; earlier electricity data are sparse.",
            "Do not impute primary energy, GDP, electricity, or source shares. Missing means the source did not publish the figure.",
            "A source mix counts as published only when all nine source shares are present and sum to 100 within one percentage point.",
            "Inside a published mix, a blank consumption cell is filled with zero because the share table is complete. Outside a published mix, consumption stays missing.",
            "GDP per person is Maddison GDP (2011 international dollars) divided by population. Energy per person is filled from primary energy and population only when OWID's own per-person figure is blank; the two definitions match.",
            "Income bands are project bins of that GDP per person (under $5,000, $5,000–$15,000, $15,000–$30,000, over $30,000). They are not World Bank income groups.",
            "Regions follow UN M.49. The Americas are split into North America and Latin America. Antarctica and countries with no UN region are dropped.",
            "Countries with neither primary energy nor electricity generation anywhere in the window are dropped.",
            "The renewables gap is the renewable share of electricity minus the renewable share of primary energy, and it is stored only when both shares exist.",
        ],
    }
    (PROCESSED / "preparation_report.json").write_text(json.dumps(report, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare the Energy Mix Atlas country-year table.")
    parser.add_argument("--refresh", action="store_true", help="Download the OWID CSV again before cleaning.")
    args = parser.parse_args()
    if args.refresh or not RAW_PATH.exists():
        download_raw(RAW_PATH)
    report = prepare(RAW_PATH)
    print(
        f"Wrote {report['country_rows']} country-years, "
        f"{report['countries']} countries, {report['mix_countries']} with a source mix."
    )
    print(f"Source-mix countries without a 1:110m polygon: {', '.join(report['mix_countries_without_polygon']) or 'none'}")


if __name__ == "__main__":
    main()
