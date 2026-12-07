What we are doing

We built an interactive dashboard, Energy Mix Atlas, for one job: looking at how the world’s energy system changed from 1990 onward, country by country. It is not a set of fixed pictures. The year, the region, and any country you pin stay in force as you move between views, and the short paragraph under each chart is calculated from those choices.

Which dataset

The data are the Our World in Data energy dataset, Creative Commons BY 4.0, for 1990–2024. OWID compiles three sources into one country-year table:





Energy Institute Statistical Review of World Energy (2025) for primary energy: coal, oil, gas, nuclear, hydro, biofuels, other renewables, solar, and wind.



Ember for electricity generation and the carbon intensity of the grid, in grams of greenhouse gas per kilowatt-hour.



Maddison Project for GDP per person, in 2011 international dollars. That series stops in 2022.

Regions follow the UN M.49 list. The map uses Natural Earth coastlines. We kept countries and left out totals such as “World” and “Europe”, so a filter is the same set of places on every chart. A complete nine-source mix is published for 79 countries. Those countries are nearly all commercial primary energy. Other countries still appear on the electricity map when Ember published a value.

The questions, and how we look at them

Each section is built for one question.

Did the primary mix change, or did low-carbon growth only keep up with demand?
The stacked area shows how many terawatt-hours of each source were used each year. Switching it to shares shows whether a source became a smaller slice of a growing total. The heatmap shows that same mix by region. The treemap shows which countries account for the energy. Together they separate “the share fell” from “the amount burned still grew.”

Where is electricity carbon-heavy, and where is the grid already low-carbon?
The map colors each country by the carbon intensity of its electricity. Hover shows the exact number. The map opens on the ticked regions, and the toolbar zooms in, zooms out, or resets. A click pins that country for the other views. The violin plots show the spread of countries inside a region, so one very small grid is not mistaken for the regional average.

Do richer countries use more energy per person, and do they run cleaner grids?
The scatter plot places GDP per person against primary energy per person. Both axes are logarithmic because the countries span several orders of magnitude. Dragging a box selects a group, and the histogram becomes the carbon intensity of those countries.

Which countries have a distinctive mix, and who moved across the window?
The country chart is one bar per source, from coal to wind. Each bar is divided into the countries on the page, and the height of a segment is that country's consumption of the source, in terawatt-hours. The Sankey shows where one country’s energy goes in the snapshot year. The slope chart connects each country’s low-carbon share at the start of the window to the share at the end. The last scatter compares the renewable share of electricity with the renewable share of all primary energy.

Defense notes

Default filters when you open the atlas: all six regions, no countries pinned, snapshot 2022, comparison window 1990–2022. The sentences on screen are computed from whatever the filters are. If you change the window, read the new sentence rather than these numbers.

1. Open on Briefing (about one minute)

State the dataset and the four questions before any chart.





The data are Our World in Data’s energy dataset, CC BY 4.0. The source mix is the Energy Institute Statistical Review. Electricity and carbon intensity are Ember. GDP is the Maddison Project, in 2011 international dollars, and it stops in 2022.



You kept countries and dropped aggregates. “World” and “Europe” are not in the table, because a filter has to mean the same thing on every chart.



79 countries publish a complete nine-source mix. In 2022 they are about 97% of primary energy summed across countries. Everyone else still appears on the electricity map.

Then read the four cards. They are the talk track.

2. Energy mix

Show the stacked area on Absolute energy first.





Fossil fuels were 87.5% of primary energy in 1990 and 82.6% in 2022, about −4.8 points.



Fossil use in terawatt-hours rose about 66%. All primary energy rose about 76%.



Coal was about 25,300 TWh in 1990 and 44,300 TWh in 2022. The coal share is close to where it started. The amount is not.



Solar and wind together were about 5% of the mix in 2022. They are visible. They are not the system.

Switch to Share of the mix. The fossil band thins only slightly. Say explicitly that a share chart on its own would overstate the transition. Click Coal in the legend to hide it, then bring it back, so the interaction is demonstrated rather than described.

The heatmap is the same year seen by region. Africa on that heatmap is Algeria, Egypt, Morocco, and South Africa, not the continent. The treemap is the amount: China, the United States, and India dominate the area. That is why a share and a total answer different questions.

3. Geography

The default map is lifecycle carbon intensity of electricity in 2022.





The generation-weighted figure is about 490 gCO₂e/kWh.



Among grids of at least 5 TWh, the low end is hydro systems such as Nepal, and the high end is Turkmenistan, above 1,300. The color scale is fixed at 0–1,400 so a different year does not repaint the legend.



The violin counts countries equally. A tiny grid can sit at the extreme without moving the weighted number. Central African Republic reports about 0 at well under 1 TWh; it is kept out of the “lowest” sentence by the 5 TWh floor, and it can still appear in the violin.

Use the toolbar to zoom in on one region, then hit reset to come back to the whole selection. Click a country and show that it lands in Pin countries, then open another section and show that the pin is still there. Switch the indicator to Coal share of electricity, then to Renewable share of primary energy. The second map goes mostly gray. That gray is unpublished, not zero. Say that, because it is the difference between the Ember country set and the Energy Institute country set.

4. Income and use

Both axes are logarithmic.





Across about 165 countries in 2022, log income and log primary energy per person move together. Pearson r is about 0.94.



Log income and the renewable share of electricity do not. r is about −0.19.



Say that this is one cross-section, not a cause. Richer countries use more energy per person. They do not, as a group, run cleaner electricity just because they are richer.

Drag a box around a cluster. The histogram becomes those countries’ carbon intensity. Hit reset on the toolbar to clear it. If someone asks about 2023 or 2024, GDP is blank after 2022 and the chart says so.

5. Country profiles

With nobody pinned, the countries are China, the United States, India, Germany, Brazil, and Norway, chosen because their mixes differ: coal, a diversified fossil system, coal-heavy growth, a nuclear phase-out with growing renewables, a hydro-heavy system, and a hydro-and-oil exporter.





Among those six, China’s low-carbon share rose by about 13 points while its primary energy rose by about 460%. The share improved and the fossil throughput still grew.



Across all 79 source-mix countries, the largest low-carbon share gain from 1990 to 2022 is Denmark, about +40 points, with primary energy slightly down and coal collapsing. The largest share decline is Lithuania, about −10 points, and its primary energy fell by about two thirds. Those are not the same event. Most of the energy drop had already happened by 2000, while the share was still high because of the Ignalina nuclear plant. Set the window to 2000–2010 and the low-carbon share falls from about 31% to about 4% as Ignalina closes. It later rebuilds on renewables. The sentence is written so a share change and an energy change are not collapsed into one story.



The Sankey is one country in one year. Norway’s flow is the hydro-heavy signature. Germany’s is still mostly oil, gas, and coal in 2022, with nuclear already small.



The diagonal scatter: almost every country sits above the line. Electricity is the cleaner of the two systems. Say the accounting caveat in one sentence. Primary energy uses the substitution method, which inflates nuclear and renewables relative to the electricity they produce, and oil for transport never enters the power mix. The gap is real and it is not a pure subtraction of like from like. The ledger states this in full.

The country bars are in terawatt-hours on purpose. Each source is one bar divided into the countries, so a country's share of its own mix is not stacked with another country's share.

6. Ledger, if there is time

Show the column filter by typing a country. Then the preparation list: ISO countries only, missing left missing, a mix counted only when the nine shares sum to 100, income bands that are yours and not the World Bank’s, and the substitution method.

7. If you are asked about a choice





Why not a pie chart of the 2022 mix? A pie cannot show that the fossil share fell while fossil terawatt-hours rose, and it cannot show change.



Why is the map not equal-area? The 1:110 million equirectangular coastline is there so the dashboard runs without a cartographic stack. High latitudes look too large. The claim is a rate by country, which the hover states exactly.



Why can 2024 look different from 2022? The source mix still covers the same 79 countries. The wider primary-energy total and GDP do not. The snapshot slider will move, and the chart will drop rows that were not published.



Why these six countries by default? So the stacked bars stay readable. The sentence under the chart still reports the fastest mover in the whole filter, so the default set does not hide Denmark.

Limits to say before anyone else does





The 79-country mix is not the world. It is almost all of commercial primary energy, and it is a poor picture of low-income countries.



Country sums are a little below OWID’s World row, because international aviation and shipping are not in a country.



Hydro, nuclear, wind, and solar in the primary mix are substitution-method figures.



Carbon intensity is for electricity, lifecycle, not for all energy.



The violins are unweighted. The sentences are weighted. Both are on the page because they answer different questions.

