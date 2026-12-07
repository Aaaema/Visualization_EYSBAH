"""Invariants of the prepared file that the dashboard actually loads."""

import json
from pathlib import Path

import pandas as pd

from energy_atlas.constants import SHARE_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data" / "processed" / "country_year.csv"
REPORT = ROOT / "data" / "processed" / "preparation_report.json"


def test_processed_panel_matches_the_cleaning_rules():
    frame = pd.read_csv(TABLE)
    report = json.loads(REPORT.read_text())
    assert frame["iso_code"].str.fullmatch(r"[A-Z]{3}").all()
    assert frame["year"].between(1990, 2024).all()
    assert "World" not in set(frame["country"])
    assert "Europe" not in set(frame["country"])
    mix = frame[frame["has_source_mix"]]
    assert mix["iso_code"].nunique() == 79
    share_sum = mix[list(SHARE_COLUMNS.values())].sum(axis=1)
    assert share_sum.sub(100).abs().max() < 0.2
    assert mix["coal_share_energy"].isna().sum() == 0
    untouched = frame.loc[~frame["has_source_mix"], "coal_share_energy"]
    assert untouched.isna().all()
    assert report["mix_countries"] == 79
    assert report["mix_share_of_summed_primary_2022"] > 90
