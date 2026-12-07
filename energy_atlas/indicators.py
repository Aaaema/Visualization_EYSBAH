"""Map indicators. Each one is a rate, so a choropleth is a fair comparison."""

from energy_atlas.theme import BURDEN_CMAP, CLEAN_CMAP, GAP_CMAP

INDICATORS = {
    "Carbon intensity of electricity": {
        "column": "carbon_intensity_elec",
        "unit": "gCO₂e/kWh",
        "cmap": BURDEN_CMAP,
        "clim": (0, 1400),
        "weight": "electricity_generation",
        "minimum_weight": 5,
        "blurb": (
            "Lifecycle greenhouse gases per kilowatt-hour generated. "
            "The color scale is fixed from 0 to 1,400 so one year can be compared with another."
        ),
    },
    "Coal share of electricity": {
        "column": "coal_share_elec",
        "unit": "% of generation",
        "cmap": BURDEN_CMAP,
        "clim": (0, 100),
        "weight": "electricity_generation",
        "minimum_weight": 5,
        "blurb": "Coal's share of electricity generation. This is a wider map than the primary-energy mix, which only 79 countries publish.",
    },
    "Renewable share of electricity": {
        "column": "renewables_share_elec",
        "unit": "% of generation",
        "cmap": CLEAN_CMAP,
        "clim": (0, 100),
        "weight": "electricity_generation",
        "minimum_weight": 5,
        "blurb": "Renewables, including hydro, as a share of electricity generation.",
    },
    "Low-carbon share of electricity": {
        "column": "low_carbon_share_elec",
        "unit": "% of generation",
        "cmap": CLEAN_CMAP,
        "clim": (0, 100),
        "weight": "electricity_generation",
        "minimum_weight": 5,
        "blurb": "Renewables plus nuclear, as a share of electricity generation.",
    },
    "Renewable share of primary energy": {
        "column": "renewables_share_energy",
        "unit": "% of primary energy",
        "cmap": CLEAN_CMAP,
        "clim": (0, 100),
        "weight": "primary_energy_consumption",
        "minimum_weight": 0,
        "blurb": "Renewables in the primary mix. Only the 79-country source mix publishes this, so most of the map stays gray.",
    },
    "Fossil share of primary energy": {
        "column": "fossil_share_energy",
        "unit": "% of primary energy",
        "cmap": BURDEN_CMAP,
        "clim": (0, 100),
        "weight": "primary_energy_consumption",
        "minimum_weight": 0,
        "blurb": "Coal, oil, and gas as a share of primary energy. Gray countries have no published source mix.",
    },
    "Electricity renewables minus primary renewables": {
        "column": "renewables_gap",
        "unit": "percentage points",
        "cmap": GAP_CMAP,
        "clim": (-20, 80),
        "weight": "primary_energy_consumption",
        "minimum_weight": 0,
        "blurb": (
            "Renewable share of electricity minus renewable share of primary energy. "
            "Positive means the grid is cleaner than the whole energy system. "
            "The two shares are not on the same accounting basis: see the ledger."
        ),
    },
}
