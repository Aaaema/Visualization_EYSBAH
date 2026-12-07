# Sources

## Energy, electricity, population, and GDP

Our World in Data, “Energy” dataset.

- Project page: https://ourworldindata.org/energy
- File used: `owid-energy-data.csv` from https://github.com/owid/energy-data
- License: Creative Commons Attribution 4.0 (CC BY 4.0)
- Codebook shipped here: `data/reference/owid-energy-codebook.csv`

OWID compiles, and the codebook names, these underlying sources:

- Energy Institute, Statistical Review of World Energy (2025), for primary energy by source. https://www.energyinst.org/statistical-review/
- Ember, yearly electricity data, for generation, generation shares, and lifecycle carbon intensity of electricity.
- U.S. Energy Information Administration, International Energy Data, for primary-energy totals beyond the Energy Institute country set.
- Bolt and van Zanden, Maddison Project Database 2023, for GDP in 2011 international dollars. https://www.rug.nl/ggdc/historicaldevelopment/maddison/
- OWID’s population series, documented at https://ourworldindata.org/population-sources

The raw extract in `data/raw/owid-energy-data.csv` is the file the cleaner reads. `python -m energy_atlas.prepare` writes `data/processed/country_year.csv` and records the SHA-256 of the raw file in `data/processed/preparation_report.json`.

## Regions

UN M.49 geographic regions, via the ISO 3166 table maintained at https://github.com/lukes/ISO-3166-Countries-with-Regional-Codes (`data/reference/unsd-m49.csv`).

The dashboard splits the Americas into North America (UN subregion “Northern America”) and Latin America (the other American subregions). Taiwan has a blank region in that table; it is coded as Asia.

## Coastlines and centers

- Natural Earth 1:110 million admin-0 countries, public domain. https://www.naturalearthdata.com/ — file `data/reference/ne_110m_admin_0_countries.geojson`
- Natural Earth 1:50 million geographic centers, public domain, for countries with no polygon at 1:110 million. Stored as `data/reference/centroids.csv`.
- Five centers were added by hand because they are absent from that centroid extract: Gibraltar, Guadeloupe, French Guiana, Martinique, and Réunion. They are approximate geographic centers, drawn as small diamonds.

## What is not a source

Income bands in the dashboard (under $5,000, $5,000–$15,000, $15,000–$30,000, over $30,000) are bins of Maddison GDP per person defined for this project. They are not the World Bank income classification, and they are not OWID’s income-group aggregate rows. Those aggregate rows were removed because they are not countries.
