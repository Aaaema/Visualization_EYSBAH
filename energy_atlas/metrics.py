"""Pure calculations shared by data preparation, tests, and the dashboard."""

from __future__ import annotations

import numpy as np
import pandas as pd

from energy_atlas.constants import (
    FOSSIL_SOURCES,
    INCOME_BINS,
    INCOME_TOP,
    INCOME_UNKNOWN,
    LOW_CARBON_SOURCES,
)


def income_band(gdp_per_capita: float | None) -> str:
    """Bin Maddison GDP per person. These are project bands, not World Bank groups."""
    if gdp_per_capita is None or (isinstance(gdp_per_capita, float) and np.isnan(gdp_per_capita)):
        return INCOME_UNKNOWN
    if pd.isna(gdp_per_capita):
        return INCOME_UNKNOWN
    for ceiling, label in INCOME_BINS:
        if gdp_per_capita < ceiling:
            return label
    return INCOME_TOP


def assign_income_band(series: pd.Series) -> pd.Series:
    return series.map(income_band)


def six_region(region: str | None, subregion: str | None) -> str | None:
    """Collapse UN M.49 regions into the six groups used on the dashboard.

    The Americas are split because North America and Latin America do not
    share an energy system. Other UN regions are kept as they are.
    """
    if region is None or (isinstance(region, float) and np.isnan(region)) or region == "":
        return None
    if region == "Americas":
        if subregion == "Northern America":
            return "North America"
        return "Latin America"
    return region


def weighted_mean(values: pd.Series, weights: pd.Series) -> float | None:
    """Average `values` with `weights`, dropping rows missing either."""
    frame = pd.DataFrame({"value": values, "weight": weights}).dropna()
    frame = frame[frame["weight"] > 0]
    total = frame["weight"].sum()
    if frame.empty or total <= 0:
        return None
    return float((frame["value"] * frame["weight"]).sum() / total)


def window_change(
    frame: pd.DataFrame,
    start: int,
    end: int,
    column: str,
    id_col: str = "iso_code",
) -> pd.DataFrame:
    """Difference in `column` between two years, for ids observed in both."""
    if start == end:
        return pd.DataFrame(columns=[id_col, "start", "end", "change"])
    left = frame.loc[frame["year"] == start, [id_col, column]].rename(columns={column: "start"})
    right = frame.loc[frame["year"] == end, [id_col, column]].rename(columns={column: "end"})
    merged = left.merge(right, on=id_col, how="inner")
    merged = merged.dropna(subset=["start", "end"])
    merged["change"] = merged["end"] - merged["start"]
    return merged.reset_index(drop=True)


def composition_totals(frame: pd.DataFrame, source_columns: dict[str, str]) -> dict[str, float]:
    """Sum terawatt-hours by source. Caller must pass rows that have a real mix."""
    totals = {}
    for label, column in source_columns.items():
        totals[label] = float(frame[column].fillna(0).sum()) if column in frame else 0.0
    return totals


def fossil_and_total(by_source: dict[str, float]) -> tuple[float, float, float | None]:
    fossil = sum(by_source.get(name, 0.0) for name in FOSSIL_SOURCES)
    low_carbon = sum(by_source.get(name, 0.0) for name in LOW_CARBON_SOURCES)
    total = fossil + low_carbon
    # Prefer the sum of every provided source so custom groupings stay consistent.
    total = sum(by_source.values())
    share = (100.0 * fossil / total) if total else None
    return fossil, total, share


def pearson(x: pd.Series, y: pd.Series) -> tuple[float | None, int]:
    """Pearson correlation after dropping pairs with a missing or non-finite value."""
    frame = pd.DataFrame({"x": x, "y": y}).replace([np.inf, -np.inf], np.nan).dropna()
    if len(frame) < 3:
        return None, int(len(frame))
    if frame["x"].nunique() < 2 or frame["y"].nunique() < 2:
        return None, int(len(frame))
    coefficient = float(np.corrcoef(frame["x"].to_numpy(), frame["y"].to_numpy())[0, 1])
    if np.isnan(coefficient):
        return None, int(len(frame))
    return coefficient, int(len(frame))


def signed(value: float | None, digits: int = 1, suffix: str = "") -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "—"
    sign = "+" if value > 0 else "−" if value < 0 else ""
    return f"{sign}{abs(value):.{digits}f}{suffix}"


def number(value: float | None, digits: int = 0) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "—"
    if digits == 0:
        return f"{value:,.0f}"
    return f"{value:,.{digits}f}"
