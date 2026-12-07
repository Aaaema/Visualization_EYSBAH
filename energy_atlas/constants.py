"""Shared definitions for sources, regions, and the study window."""

YEAR_MIN = 1990
YEAR_MAX = 2024
GDP_YEAR_MAX = 2022

REGIONS = [
    "Africa",
    "Asia",
    "Europe",
    "Latin America",
    "North America",
    "Oceania",
]

# Bottom-to-top order for stacked composition: fossil fuels, then nuclear,
# then renewables, with the newer electricity sources last.
SOURCES = [
    ("coal", "Coal"),
    ("oil", "Oil"),
    ("gas", "Gas"),
    ("nuclear", "Nuclear"),
    ("hydro", "Hydro"),
    ("biofuel", "Biofuels"),
    ("other_renewable", "Other renewables"),
    ("solar", "Solar"),
    ("wind", "Wind"),
]

SOURCE_NAMES = [label for _, label in SOURCES]

CONSUMPTION_COLUMNS = {
    "coal": "coal_consumption",
    "oil": "oil_consumption",
    "gas": "gas_consumption",
    "nuclear": "nuclear_consumption",
    "hydro": "hydro_consumption",
    "biofuel": "biofuel_consumption",
    "other_renewable": "other_renewable_consumption",
    "solar": "solar_consumption",
    "wind": "wind_consumption",
}

SHARE_COLUMNS = {
    "coal": "coal_share_energy",
    "oil": "oil_share_energy",
    "gas": "gas_share_energy",
    "nuclear": "nuclear_share_energy",
    "hydro": "hydro_share_energy",
    "biofuel": "biofuel_share_energy",
    "other_renewable": "other_renewables_share_energy",
    "solar": "solar_share_energy",
    "wind": "wind_share_energy",
}

FOSSIL_SOURCES = ["Coal", "Oil", "Gas"]
LOW_CARBON_SOURCES = [name for name in SOURCE_NAMES if name not in FOSSIL_SOURCES]

# Contrasting mixes used when the reader has not pinned countries yet.
DEFAULT_COUNTRIES = [
    "China",
    "United States",
    "India",
    "Germany",
    "Brazil",
    "Norway",
]

INCOME_BINS = [
    (5_000, "Under $5,000"),
    (15_000, "$5,000–$15,000"),
    (30_000, "$15,000–$30,000"),
]
INCOME_TOP = "Over $30,000"
INCOME_UNKNOWN = "Unknown"

REGION_COLORS = {
    "Africa": "#c47b2b",
    "Asia": "#0f6e6b",
    "Europe": "#3d5a80",
    "Latin America": "#6a8f4e",
    "North America": "#b85c38",
    "Oceania": "#7a5ea7",
}

SOURCE_COLORS = {
    "Coal": "#2c2a28",
    "Oil": "#d4652f",
    "Gas": "#e2b340",
    "Nuclear": "#6d5a9a",
    "Hydro": "#2f7ea1",
    "Biofuels": "#8d6a45",
    "Other renewables": "#7d9a59",
    "Solar": "#e39b12",
    "Wind": "#2f9e8f",
}

COUNTRY_PALETTE = [
    "#0f6e6b",
    "#c45c26",
    "#3d5a80",
    "#6a8f4e",
    "#7a5ea7",
    "#a68412",
    "#9c3b4a",
    "#3f6f8f",
]
