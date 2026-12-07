"""Tests for the cleaning rules. They use a tiny table, not the full download."""

import pandas as pd

from energy_atlas.metrics import income_band, pearson, six_region, weighted_mean, window_change
from energy_atlas.prepare import clean_country_table


def _raw_row(**overrides):
    base = {
        "country": "Example",
        "year": 2010,
        "iso_code": "EXA",
        "population": 1_000_000,
        "gdp": 10_000_000_000,
        "primary_energy_consumption": 10.0,
        "energy_per_capita": 10_000.0,
        "energy_per_gdp": 1.0,
        "electricity_generation": 4.0,
        "carbon_intensity_elec": 400.0,
        "fossil_fuel_consumption": 8.0,
        "renewables_consumption": 2.0,
        "low_carbon_consumption": 2.0,
        "fossil_share_energy": 80.0,
        "renewables_share_energy": 20.0,
        "low_carbon_share_energy": 20.0,
        "fossil_share_elec": 70.0,
        "renewables_share_elec": 30.0,
        "coal_share_elec": 40.0,
        "gas_share_elec": 30.0,
        "nuclear_share_elec": 0.0,
        "hydro_share_elec": 20.0,
        "solar_share_elec": 5.0,
        "wind_share_elec": 5.0,
        "low_carbon_share_elec": 30.0,
        "coal_consumption": 5.0,
        "oil_consumption": 2.0,
        "gas_consumption": 1.0,
        "nuclear_consumption": 0.0,
        "hydro_consumption": 1.0,
        "biofuel_consumption": 0.5,
        "other_renewable_consumption": 0.2,
        "solar_consumption": 0.2,
        "wind_consumption": 0.1,
        "coal_share_energy": 50.0,
        "oil_share_energy": 20.0,
        "gas_share_energy": 10.0,
        "nuclear_share_energy": 0.0,
        "hydro_share_energy": 10.0,
        "biofuel_share_energy": 5.0,
        "other_renewables_share_energy": 2.0,
        "solar_share_energy": 2.0,
        "wind_share_energy": 1.0,
    }
    base.update(overrides)
    return base


REGIONS = pd.DataFrame(
    [
        {"iso_code": "EXA", "un_region": "Europe", "un_subregion": "Northern Europe"},
        {"iso_code": "USA", "un_region": "Americas", "un_subregion": "Northern America"},
        {"iso_code": "BRA", "un_region": "Americas", "un_subregion": "South America"},
        {"iso_code": "AFG", "un_region": "Asia", "un_subregion": "Southern Asia"},
    ]
)


def test_aggregates_without_iso_are_removed():
    raw = pd.DataFrame(
        [
            _raw_row(),
            _raw_row(country="World", iso_code=None, year=2010),
            _raw_row(country="USSR", iso_code=pd.NA, year=2010),
        ]
    )
    cleaned, notes = clean_country_table(raw, REGIONS)
    assert set(cleaned["country"]) == {"Example"}
    assert notes["rows_without_iso"] == 2


def test_missing_source_shares_stay_missing():
    raw = pd.DataFrame(
        [
            _raw_row(
                country="Afghanistan",
                iso_code="AFG",
                fossil_share_energy=None,
                coal_share_energy=None,
                oil_share_energy=None,
                gas_share_energy=None,
                nuclear_share_energy=None,
                hydro_share_energy=None,
                biofuel_share_energy=None,
                other_renewables_share_energy=None,
                solar_share_energy=None,
                wind_share_energy=None,
                coal_consumption=None,
                oil_consumption=None,
            )
        ]
    )
    cleaned, _notes = clean_country_table(raw, REGIONS)
    row = cleaned.iloc[0]
    assert bool(row["has_source_mix"]) is False
    assert pd.isna(row["coal_share_energy"])
    assert pd.isna(row["coal_consumption"])


def test_gdp_per_capita_and_income_band():
    raw = pd.DataFrame([_raw_row(gdp=6_000_000_000, population=1_000_000)])
    cleaned, _notes = clean_country_table(raw, REGIONS)
    assert cleaned.iloc[0]["gdp_per_capita"] == 6000
    assert cleaned.iloc[0]["income_band"] == "$5,000–$15,000"
    assert income_band(None) == "Unknown"
    assert income_band(45000) == "Over $30,000"


def test_americas_are_split():
    assert six_region("Americas", "Northern America") == "North America"
    assert six_region("Americas", "South America") == "Latin America"
    assert six_region("Asia", "Eastern Asia") == "Asia"
    raw = pd.DataFrame(
        [
            _raw_row(country="United States", iso_code="USA"),
            _raw_row(country="Brazil", iso_code="BRA"),
        ]
    )
    cleaned, _notes = clean_country_table(raw, REGIONS)
    regions = dict(zip(cleaned["iso_code"], cleaned["region"]))
    assert regions == {"USA": "North America", "BRA": "Latin America"}


def test_years_outside_the_window_are_dropped():
    raw = pd.DataFrame([_raw_row(year=1980), _raw_row(year=2010), _raw_row(year=2030)])
    cleaned, notes = clean_country_table(raw, REGIONS)
    assert list(cleaned["year"]) == [2010]
    assert notes["rows_outside_window"] == 2


def test_window_change_and_weighted_mean():
    frame = pd.DataFrame(
        {
            "iso_code": ["A", "A", "B", "B", "C"],
            "year": [2000, 2010, 2000, 2010, 2000],
            "share": [10.0, 25.0, 40.0, 30.0, 5.0],
        }
    )
    change = window_change(frame, 2000, 2010, "share")
    assert set(zip(change["iso_code"], change["change"])) == {("A", 15.0), ("B", -10.0)}
    assert weighted_mean(pd.Series([10.0, 40.0, None]), pd.Series([1.0, 3.0, 5.0])) == 32.5
    assert weighted_mean(pd.Series([None]), pd.Series([1.0])) is None


def test_pearson_needs_variation():
    coefficient, count = pearson(pd.Series([1.0, 2.0, 3.0, 4.0]), pd.Series([1.0, 2.0, 3.0, 5.0]))
    assert count == 4
    assert coefficient is not None and coefficient > 0.9
    assert pearson(pd.Series([1.0, 1.0, 1.0]), pd.Series([1.0, 2.0, 3.0]))[0] is None


def test_country_with_no_energy_is_dropped():
    raw = pd.DataFrame(
        [
            _raw_row(),
            _raw_row(
                country="Empty",
                iso_code="USA",
                primary_energy_consumption=None,
                electricity_generation=None,
                energy_per_capita=None,
            ),
        ]
    )
    cleaned, notes = clean_country_table(raw, REGIONS)
    assert set(cleaned["iso_code"]) == {"EXA"}
    assert notes["countries_with_no_energy"] == 1
