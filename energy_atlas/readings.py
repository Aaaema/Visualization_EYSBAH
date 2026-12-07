"""Sentences computed from the current filter. The dashboard does not hard-code findings."""

from __future__ import annotations

import numpy as np
import pandas as pd

from energy_atlas.constants import FOSSIL_SOURCES
from energy_atlas.metrics import number, pearson, signed, weighted_mean


def _direction(delta: float, up: str = "rose", down: str = "fell") -> str:
    if abs(delta) < 1e-9:
        return "did not change"
    return up if delta > 0 else down


def mix_reading(
    start_totals: dict[str, float],
    end_totals: dict[str, float],
    year_start: int,
    year_end: int,
    country_count: int,
) -> str:
    """Compare the fossil share with the fossil amount, so a share chart cannot hide growth."""
    if not start_totals or not end_totals:
        return "This filter has no published source mix at both ends of the comparison window."
    total_start = sum(start_totals.values())
    total_end = sum(end_totals.values())
    if total_start <= 0 or total_end <= 0:
        return "This filter has no published source mix at both ends of the comparison window."
    fossil_start = sum(start_totals.get(name, 0.0) for name in FOSSIL_SOURCES)
    fossil_end = sum(end_totals.get(name, 0.0) for name in FOSSIL_SOURCES)
    share_start = 100 * fossil_start / total_start
    share_end = 100 * fossil_end / total_end
    fossil_pct = 100 * (fossil_end - fossil_start) / fossil_start if fossil_start else 0
    total_pct = 100 * (total_end - total_start) / total_start
    coal_start = start_totals.get("Coal", 0.0)
    coal_end = end_totals.get("Coal", 0.0)
    new_renewables = end_totals.get("Solar", 0.0) + end_totals.get("Wind", 0.0)
    sentence = (
        f"Across {country_count} countries with a source mix, fossil fuels were "
        f"{share_start:.1f}% of primary energy in {year_start} and {share_end:.1f}% in {year_end} "
        f"({signed(share_end - share_start)} points). "
        f"Fossil use {_direction(fossil_pct)} {abs(fossil_pct):.0f}% in terawatt-hours, "
        f"and all primary energy {_direction(total_pct)} {abs(total_pct):.0f}%. "
        f"Coal went from {number(coal_start)} to {number(coal_end)} TWh. "
        f"Solar and wind together were {number(new_renewables)} TWh in {year_end}, "
        f"{100 * new_renewables / total_end:.1f}% of the mix."
    )
    if (share_end - share_start) < -0.3 and fossil_pct > 1:
        sentence += " The share fell while the amount burned grew, so a share chart on its own would overstate the shift."
    elif (share_end - share_start) > 0.3 and fossil_pct < -1:
        sentence += " Here the fossil share and the fossil amount moved in the same direction."
    return sentence


def geography_reading(frame: pd.DataFrame, spec: dict, year: int) -> str:
    column = spec["column"]
    weight = spec["weight"]
    observed = frame.dropna(subset=[column])
    if observed.empty:
        return f"No country in this filter publishes {spec['unit']} for {year}."
    weighted = None
    if weight in observed.columns:
        weighted = weighted_mean(observed[column], observed[weight])
    floor = spec.get("minimum_weight") or 0
    substantial = observed
    if floor and weight in observed.columns:
        substantial = observed[observed[weight] >= floor]
        if substantial.empty:
            substantial = observed
            floor = 0
    low = substantial.loc[substantial[column].idxmin()]
    high = substantial.loc[substantial[column].idxmax()]
    weighted_text = ""
    if weighted is not None:
        weighted_text = (
            f"The {('generation' if weight == 'electricity_generation' else 'energy')}-weighted "
            f"figure is {weighted:,.1f} {spec['unit']}. "
        )
    who = f" Among systems of at least {floor:.0f} TWh, the" if floor else " The"
    return (
        f"In {year}, {observed['iso_code'].nunique()} countries in the filter have this indicator. "
        f"{weighted_text}"
        f"{who} lowest is {low['country']} at {low[column]:,.1f} and the highest is {high['country']} at {high[column]:,.1f}. "
        "The violin counts countries equally, so a small system can sit at the extreme without moving the weighted figure."
    )


def income_reading(frame: pd.DataFrame, year: int, brushed: pd.DataFrame | None = None) -> str:
    usable = frame.dropna(subset=["gdp_per_capita", "energy_per_capita"])
    usable = usable[(usable["gdp_per_capita"] > 0) & (usable["energy_per_capita"] > 0)]
    if len(usable) < 8:
        return f"Not enough countries in {year} have both GDP and energy use under this filter. GDP per person ends in 2022."
    income_energy, count = pearson(np.log10(usable["gdp_per_capita"]), np.log10(usable["energy_per_capita"]))
    renew = usable.dropna(subset=["renewables_share_elec"])
    income_renew, renew_count = pearson(np.log10(renew["gdp_per_capita"]), renew["renewables_share_elec"])
    energy_text = "not defined"
    if income_energy is not None:
        energy_text = f"{income_energy:.2f} across {count} countries"
    renew_text = "not defined"
    if income_renew is not None:
        renew_text = f"{income_renew:.2f} across {renew_count} countries"
    text = (
        f"In {year}, log income and log primary energy per person move together "
        f"(Pearson r = {energy_text}). Log income and the renewable share of electricity do not "
        f"(Pearson r = {renew_text}). These are descriptions of one cross-section, not a claim that income causes either outcome."
    )
    if brushed is not None and len(brushed) and len(brushed) < len(usable):
        text += f" The brush currently holds {len(brushed)} countries; the histogram is their carbon-intensity distribution."
    return text


def _energy_clause(row) -> str:
    if pd.isna(row.start_twh) or pd.isna(row.end_twh) or row.start_twh == 0:
        return "primary energy is incomplete"
    pct = 100 * (row.end_twh - row.start_twh) / row.start_twh
    return f"primary energy {_direction(pct)} {abs(pct):.0f}%"


def _mover_sentence(change: pd.DataFrame, year_start: int, year_end: int, scope: str) -> str:
    rising = change.loc[change["change"].idxmax()]
    falling = change.loc[change["change"].idxmin()]
    return (
        f"From {year_start} to {year_end}, the largest low-carbon share gain {scope} is "
        f"{rising['country']} ({signed(rising['change'])} points, {_energy_clause(rising)}). "
        f"The largest decline is {falling['country']} ({signed(falling['change'])} points, {_energy_clause(falling)})."
    )


def profile_reading(change: pd.DataFrame, year_start: int, year_end: int, context: pd.DataFrame | None = None) -> str:
    if change.empty:
        return "None of the countries on this chart publish a low-carbon share at both ends of the window."
    text = _mover_sentence(change, year_start, year_end, "among the countries drawn here")
    text += " A share can rise because low-carbon supply grew or because fossil-heavy demand shrank. The energy clause is there so those two are not confused."
    if context is None or context.empty:
        return text
    shown = set(change["country"])
    wider = context[~context["country"].isin(shown)]
    if wider.empty:
        return text
    # Only add the wider comparison when it names someone who is not already on the chart.
    extra_up = context.loc[context["change"].idxmax(), "country"]
    extra_down = context.loc[context["change"].idxmin(), "country"]
    if extra_up in shown and extra_down in shown:
        return text
    text += " " + _mover_sentence(context, year_start, year_end, "across every source-mix country in the filter")
    return text
