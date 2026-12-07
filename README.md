# Energy Mix Atlas

An interactive dashboard for a data-visualization project. It uses the [Our World in Data energy dataset](https://ourworldindata.org/energy) to ask four questions about primary energy and electricity from 1990 to 2024.

The dashboard is built with [Panel](https://panel.holoviz.org/), [HoloViews](https://holoviews.org/), and [hvPlot](https://hvplot.holoviz.org/). All three are listed on [PyViz.org](https://pyviz.org/). HoloViews draws through Bokeh, so the charts can be filtered, hovered, zoomed, brushed, and clicked.

## The questions

1. **Energy mix.** Did the primary mix change, or did low-carbon growth only keep up with demand?
2. **Geography.** Where is electricity carbon-heavy, and where is the grid already low-carbon?
3. **Income and use.** Do richer countries use more energy per person, and do they run cleaner grids?
4. **Country profiles.** Which countries have a distinctive mix, and who moved across the years you choose?

Each section of the dashboard is built for one question. The sentence under each chart is computed from the current filters, not written in advance.

## How to use it

Filters in the left column apply to every section.

- **Snapshot year** sets the map, the heatmap, the treemap, the profiles, and the table.
- **Play years** steps that year through the comparison window.
- **Comparison window** sets the start and end used by the stacked area, the slope chart, and the change sentences.
- **Regions** and **Pin countries** narrow the set. Pinning a country on the map carries it into the other sections. Countries marked “mix” are the ones with a full source breakdown.
- **Only the 79-country source mix** drops everyone else, which is useful when you want the map and the income chart on the same country set as the mix charts.
- **Mix chart** switches the area between terawatt-hours and shares.
- **Map indicator** changes what the choropleth and the violins show.
- **Sankey country** picks the country whose primary energy is drawn as a flow.

On the income chart, the box-select tool is active: drag a rectangle and the histogram updates to those countries. The toolbar resets the brush. Scrolling the page moves between charts. Each chart’s toolbar zooms in, zooms out, and resets to the countries in the current filter. The map opens on the ticked regions; zoom out to see the rest of the world. Changing the year repaints that map and the regional violins in place, so Play years can step through the window without drawing the page again. Click a source in a legend to hide it.

## Run it

```bash
cd visualization-project
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m panel serve app.py --port 8741 --index app.py
```

Open the address the command prints. With `--index app.py` that is the site root. Without `--index`, the same dashboard is at `/app`. `app.py` also assigns that dashboard to `app`, the ASGI application a host imports. The prepared table is already in `data/processed`, so the dashboard runs offline. To rebuild it from the raw file:

```bash
python -m energy_atlas.prepare
```

`--refresh` downloads the Our World in Data CSV again before cleaning. Tests:

```bash
python -m pytest
```

## Data

Full citation, the cleaning rules, and the substitution-method warning are in the **Data ledger** section of the dashboard and in `data/SOURCES.md`.

In short: country rows only (no “World” or “Europe” aggregates), years 1990–2024, missing values left missing, and a source mix accepted only when all nine shares are present and sum to 100. In 2022 the 79 countries with that mix account for about 97% of primary energy summed across countries. GDP per person ends in 2022. Income bands are project bins of Maddison GDP, not World Bank groups.

## Why these charts

| Question | Chart | Why this one |
| --- | --- | --- |
| Did the mix change in amount, or only in share? | Stacked area, with a switch | Composition of a total over time. The switch stops a share chart from hiding growth in terawatt-hours. |
| How do regions differ in one year? | Heatmap | Two categories (place and source) and one magnitude (share). |
| Who actually consumes the energy? | Treemap | Area encodes the amount. Shares hide how concentrated use is. |
| Where? | Choropleth | The indicators are rates, so equal visual weight per country is fair. Gray means unpublished, not zero. |
| What does the spread look like? | Violin | The shape of the country distribution, which a weighted average hides. |
| Income against energy use | Bubble scatter with linked histogram | Two quantities, region as color, population as area. Brushing shows the carbon intensity of the countries you box in. |
| A country's signature | Stacked bar | One bar per source, from coal to wind, divided into the countries on the page. Segment height is that country's consumption in terawatt-hours. |
| Where one country's energy goes | Sankey | A flow from the total into the sources. |
| Who moved between two years? | Slope chart | One measure, two dates, several countries. |
| Is the grid ahead of the whole system? | Scatter against a diagonal | Position relative to the line is the comparison. |
| What is the exact number? | Filterable table | Search and sort the same rows the charts use. |

A slope chart is a two-point comparison, and the stacked area is there because composition over time is the question. The country page uses one bar per source, divided into the countries, in terawatt-hours. Variety was not the aim.

## Design

Source colors mean energy sources, and they are the same on the area chart and the Sankey. Region colors mean regions, and they are the same on the treemap, the bubbles, and the violins. On the map and the heatmap, color means the size of the indicator, because the categories are already on the axes or in the geography. Deltas are signed numbers, not red and green, because “up” is not automatically bad.

The map is equirectangular and uses Natural Earth 1:110 million coastlines. Very small territories are diamonds. That projection inflates high latitudes. It is good enough to compare countries, and it does not pretend to be an equal-area map.

## Project layout

```
app.py                      Panel entry point
energy_atlas/prepare.py     Cleaning rules
energy_atlas/dashboard.py   Filters and sections
energy_atlas/charts.py      HoloViews and hvPlot charts
energy_atlas/readings.py    Sentences computed from the filter
data/raw/                   OWID extract the cleaner reads
data/processed/             Country-year table the dashboard loads
data/reference/             Codebook, UN regions, coastlines, centers
tests/                      Cleaning rules and the prepared file
PRESENTATION.md             Notes for the project defense
```

## Libraries

- **Panel** lays out the dashboard and owns the widgets.
- **HoloViews** draws the stacked area, choropleth, treemap, country stacked bars, Sankey, slope chart, and the linked brush on the income scatter.
- **hvPlot** draws the source heatmap, the regional violins, and the electricity-versus-primary scatter.
- **Bokeh** is the rendering backend for those charts (hover, zoom, tap, box select).

Datashader and GeoViews are also on PyViz.org. They are not used. A country-year table of this size does not need rasterization, and the geographic question is a rate by country, which a polygon choropleth answers without a projected cartographic stack.
