"""The Energy Mix Atlas layout, filters, and section views."""

from __future__ import annotations

from html import escape

import pandas as pd
import panel as pn
import param
from panel.param import ParamMethod
from param import Skip

from energy_atlas.charts import (
    carbon_histogram,
    consumption_treemap,
    gap_scatter,
    income_points,
    sankey_mix,
    slope_chart,
    source_heatmap,
    stacked_mix,
    stacked_share_bars,
)
from energy_atlas.fast_figures import LiveMap, LiveViolin
from energy_atlas.constants import (
    CONSUMPTION_COLUMNS,
    DEFAULT_COUNTRIES,
    REGIONS,
    SOURCE_NAMES,
    SOURCES,
    YEAR_MAX,
    YEAR_MIN,
)
from energy_atlas.data import load_bundle
from energy_atlas.indicators import INDICATORS
from energy_atlas.metrics import signed, weighted_mean
from energy_atlas.readings import geography_reading, income_reading, mix_reading, profile_reading

SECTIONS = ["Briefing", "Energy mix", "Geography", "Income and use", "Country profiles", "Data ledger"]

QUESTIONS = {
    "Energy mix": "Did the primary mix change, or did low-carbon growth only keep up with demand?",
    "Geography": "Where is electricity carbon-heavy, and where is the grid already low-carbon?",
    "Income and use": "Do richer countries use more energy per person, and do they run cleaner grids?",
    "Country profiles": "Which countries have a distinctive mix, and who moved across the window?",
}


class Atlas(param.Parameterized):
    """One filter state, shared by every section."""

    section = param.Selector(default="Briefing", objects=SECTIONS)
    year = param.Integer(default=2022, bounds=(YEAR_MIN, YEAR_MAX))
    year_start = param.Integer(default=1990, bounds=(YEAR_MIN, YEAR_MAX))
    year_end = param.Integer(default=2022, bounds=(YEAR_MIN, YEAR_MAX))
    regions = param.ListSelector(default=REGIONS.copy(), objects=REGIONS)
    countries = param.List(default=[])
    mix_only = param.Boolean(default=False)
    mix_mode = param.Selector(default="Absolute energy", objects=["Absolute energy", "Share of the mix"])
    map_indicator = param.Selector(default="Carbon intensity of electricity", objects=list(INDICATORS))
    focus = param.Selector(default="Norway", objects=DEFAULT_COUNTRIES)
    playing = param.Boolean(default=False)

    def __init__(self, **params):
        super().__init__(**params)
        self.frame, self.rings, self.meta, self.report = load_bundle()
        self.name_by_iso = dict(zip(self.meta["iso_code"], self.meta["country"]))
        self._income_linker = None
        self._current = None
        self._in_view = False
        self._empty_layout = None
        self._mix_layout = None
        self._geo_layout = None
        self._profile_layout = None
        self._profile_empty = None
        self._ledger_layout = None
        self._mix_keys = {}
        self._profile_keys = {}
        self._build_widgets()
        self._refresh_country_options()
        self.view = self._layout()

    def _build_widgets(self):
        self.section_buttons = pn.widgets.RadioButtonGroup.from_param(self.param.section, name="", button_type="default")
        self.year_slider = pn.widgets.IntSlider.from_param(self.param.year, name="Snapshot year", step=1)
        self.window = pn.widgets.IntRangeSlider(
            name="Comparison window",
            start=YEAR_MIN,
            end=YEAR_MAX,
            value=(self.year_start, self.year_end),
            step=1,
        )
        self.window.param.watch(self._on_window, "value")
        self.region_box = pn.widgets.CheckBoxGroup.from_param(self.param.regions, name="Regions", inline=False)
        self.all_regions = pn.widgets.Button(name="Tick all regions", width=160)
        self.all_regions.on_click(self._restore_regions)
        self.mix_check = pn.widgets.CheckBoxGroup(
            options=["Only the 79-country source mix"],
            value=[],
            inline=False,
        )
        self.mix_check.param.watch(self._on_mix_check, "value")
        self.country_widget = pn.widgets.MultiChoice(
            name="Pin countries",
            options=[],
            value=[],
            placeholder="Search by country",
            delete_button=True,
        )
        self.country_widget.param.watch(self._on_country_widget, "value")
        self.indicator_widget = pn.widgets.Select.from_param(self.param.map_indicator, name="Map indicator")
        self.mode_widget = pn.widgets.RadioButtonGroup.from_param(self.param.mix_mode, name="Mix chart")
        self.focus_widget = pn.widgets.Select.from_param(self.param.focus, name="Sankey country")
        self.play_button = pn.widgets.Button(name="Play years", width=130)
        self.clear_button = pn.widgets.Button(name="Clear pins", width=110)
        self.play_button.on_click(self._toggle_play)
        self.clear_button.on_click(lambda _event: setattr(self, "countries", []))
        self._chart_pane = ParamMethod(
            self.chart_view,
            loading_indicator=True,
            defer_load=True,
            min_height=520,
            sizing_mode="stretch_width",
            css_classes=["chart-stage"],
        )
        pn.state.onload(self._arm_clock)

    def _layout(self):
        sidebar = pn.Column(
            pn.pane.HTML("<p class='side-label'>Filter</p><p class='side-note'>These apply to every section. Pinning a country carries it from the map into the other views. Charts open on the countries in view. The toolbar zooms in, zooms out, and resets to that full view.</p>"),
            self.year_slider,
            pn.Row(self.play_button, self.clear_button),
            self.window,
            self.region_box,
            self.all_regions,
            self.mix_check,
            self.country_widget,
            pn.pane.HTML("<p class='side-label'>Chart controls</p>"),
            self.mode_widget,
            self.indicator_widget,
            self.focus_widget,
            self.scope_line,
            width=300,
            min_width=280,
            css_classes=["sidebar"],
        )
        return pn.Column(
            pn.pane.HTML(
                """
                <p class="kicker">Primary energy and electricity, 1990–2024</p>
                <h1 class="atlas-title">Energy Mix Atlas</h1>
                <p class="deck">An instrument for one question at a time: whether the mix changed, where the grid is dirty, how income and energy use sit together, and which countries break the pattern.</p>
                """
            ),
            pn.Column(self.section_buttons, css_classes=["nav-sections"]),
            self.kpi_row,
            pn.Row(
                sidebar,
                self._chart_pane,
                sizing_mode="stretch_width",
                css_classes=["workspace"],
            ),
            pn.pane.HTML(
                "<p class='footer'>Energy data: Our World in Data, compiled from the Energy Institute Statistical Review of World Energy (2025), Ember electricity data, the U.S. Energy Information Administration, and the Maddison Project. Regions: UN M.49. Coastlines: Natural Earth, public domain. License for the energy dataset: CC BY 4.0.</p>"
            ),
            css_classes=["atlas"],
            sizing_mode="stretch_width",
        )

    def _arm_clock(self):
        if getattr(self, "_clock", None) is None:
            self._clock = pn.state.add_periodic_callback(self._tick, period=400)

    def _tick(self):
        if not self.playing:
            return
        nxt = self.year + 1
        if nxt > self.year_end:
            nxt = self.year_start
        self.year = nxt

    def _toggle_play(self, _event):
        self.playing = not self.playing
        self.play_button.name = "Pause" if self.playing else "Play years"

    def _on_window(self, event):
        start, end = (int(event.new[0]), int(event.new[1]))
        self.year_start = start
        self.year_end = end
        if self.year < start:
            self.year = start
        elif self.year > end:
            self.year = end
        self.year_slider.start = start
        self.year_slider.end = end

    def _restore_regions(self, _event=None):
        if list(self.regions) != list(REGIONS):
            self.regions = list(REGIONS)

    def _on_mix_check(self, event):
        selected = "Only the 79-country source mix" in list(event.new or [])
        if selected != self.mix_only:
            self.mix_only = selected

    def _region_filter(self) -> list:
        selected = list(self.regions)
        if selected:
            return selected
        if self.mix_only:
            return list(REGIONS)
        return []

    def _on_country_widget(self, event):
        value = list(event.new or [])
        if value != list(self.countries):
            self.countries = value

    @param.depends("countries", watch=True)
    def _push_countries(self):
        if not hasattr(self, "country_widget"):
            return
        if list(self.country_widget.value or []) != list(self.countries):
            self.country_widget.value = list(self.countries)

    @param.depends("regions", "mix_only", watch=True)
    def _refresh_country_options(self):
        if not hasattr(self, "country_widget"):
            return
        meta = self._meta(ignore_pins=True)
        options = {
            f"{row.country} — {row.region}" + (" · mix" if row.publishes_mix else ""): row.country
            for row in meta.sort_values("country").itertuples(index=False)
        }
        self.country_widget.options = options
        kept = [name for name in self.countries if name in options.values()]
        if kept != list(self.countries):
            self.countries = kept

    def _meta(self, ignore_pins=False) -> pd.DataFrame:
        meta = self.meta[self.meta["region"].isin(self._region_filter())]
        if self.mix_only:
            meta = meta[meta["publishes_mix"]]
        if self.countries and not ignore_pins:
            meta = meta[meta["country"].isin(self.countries)]
        return meta

    def _frame(self, year=None, mix=False, ignore_pins=False) -> pd.DataFrame:
        data = self.frame[self.frame["region"].isin(self._region_filter())]
        if year is None:
            data = data[data["year"].between(self.year_start, self.year_end)]
        else:
            data = data[data["year"] == year]
        if mix or self.mix_only:
            data = data[data["has_source_mix"]]
        if self.countries and not ignore_pins:
            data = data[data["country"].isin(self.countries)]
        return data

    def _paired_isos(self, data: pd.DataFrame, column: str, start: int, end: int) -> set[str]:
        left = set(data.loc[(data["year"] == start) & data[column].notna(), "iso_code"])
        right = set(data.loc[(data["year"] == end) & data[column].notna(), "iso_code"])
        return left & right

    @param.depends("year", "year_start", "year_end", "regions", "countries", "mix_only")
    def scope_line(self):
        meta = self._meta()
        mix = int(meta["publishes_mix"].sum()) if len(meta) else 0
        pins = f" · {len(self.countries)} pinned" if self.countries else ""
        text = (
            f"Snapshot {self.year}. Window {self.year_start}–{self.year_end}. "
            f"{len(meta)} countries in view, {mix} with a source mix{pins}."
        )
        return pn.pane.HTML(f"<p class='scope'>{escape(text)}</p>")

    @param.depends("year", "year_start", "regions", "countries", "mix_only")
    def kpi_row(self):
        data = self._frame(ignore_pins=False)
        cards = [
            self._total_card(data, "primary_energy_consumption", "Primary energy", "TWh"),
            self._share_card(data, "Coal", "Oil", "Gas", label="Fossil share", unit="of primary energy"),
            self._low_carbon_card(data),
            self._weighted_card(data, "renewables_share_elec", "electricity_generation", "Renewable electricity", "%"),
            self._weighted_card(data, "carbon_intensity_elec", "electricity_generation", "Carbon intensity", "gCO₂e/kWh"),
        ]
        return pn.pane.HTML("<div class='kpi-row'>" + "".join(cards) + "</div>")

    def _endpoints(self, data, column):
        both = self._paired_isos(data, column, self.year_start, self.year)
        return both

    def _total_card(self, data, column, label, unit):
        both = self._endpoints(data, column)
        start = data[(data["year"] == self.year_start) & data["iso_code"].isin(both)]
        end = data[(data["year"] == self.year) & data["iso_code"].isin(both)]
        start_value = float(start[column].sum()) if len(start) else None
        end_value = float(end[column].sum()) if len(end) else None
        delta = "—"
        if start_value and end_value:
            delta = f"{signed(100 * (end_value - start_value) / start_value, 0)}% since {self.year_start}, same {len(both)} countries"
        return self._card(label, end_value, unit, delta, digits=0)

    def _share_card(self, data, *sources, label, unit):
        mix = data[data["has_source_mix"]].copy()
        both = set.intersection(
            *[self._paired_isos(mix, CONSUMPTION_COLUMNS[key], self.year_start, self.year) for key, name in SOURCES if name in sources]
        ) if len(mix) else set()
        def share(year):
            part = mix[(mix["year"] == year) & mix["iso_code"].isin(both)]
            total = float(part["primary_energy_consumption"].sum())
            fossil = float(sum(part[CONSUMPTION_COLUMNS[key]].sum() for key, name in SOURCES if name in sources))
            if total <= 0:
                return None
            return 100 * fossil / total
        end_value = share(self.year)
        start_value = share(self.year_start)
        delta = "—"
        if start_value is not None and end_value is not None:
            delta = f"{signed(end_value - start_value)} points since {self.year_start}"
        return self._card(label, end_value, unit, delta, digits=1)

    def _low_carbon_card(self, data):
        mix = data[data["has_source_mix"]]
        both = self._paired_isos(mix, "low_carbon_share_energy", self.year_start, self.year)
        def share(year):
            part = mix[(mix["year"] == year) & mix["iso_code"].isin(both)]
            return weighted_mean(part["low_carbon_share_energy"], part["primary_energy_consumption"])
        end_value, start_value = share(self.year), share(self.year_start)
        delta = "—"
        if start_value is not None and end_value is not None:
            delta = f"{signed(end_value - start_value)} points since {self.year_start}"
        return self._card("Low-carbon share", end_value, "of primary energy", delta, digits=1)

    def _weighted_card(self, data, column, weight, label, unit):
        both = self._paired_isos(data, column, self.year_start, self.year) & self._paired_isos(data, weight, self.year_start, self.year)
        def value(year):
            part = data[(data["year"] == year) & data["iso_code"].isin(both)]
            return weighted_mean(part[column], part[weight])
        end_value, start_value = value(self.year), value(self.year_start)
        delta = "—"
        if start_value is not None and end_value is not None:
            digits = 0 if column == "carbon_intensity_elec" else 1
            delta = f"{signed(end_value - start_value, digits)} since {self.year_start}"
        digits = 0 if column == "carbon_intensity_elec" else 1
        return self._card(label, end_value, unit, delta, digits=digits)

    def _card(self, label, value, unit, delta, digits):
        shown = "—" if value is None else (f"{value:,.{digits}f}")
        return (
            "<div class='kpi'>"
            f"<div class='kpi-label'>{escape(label)}</div>"
            f"<div class='kpi-value'>{shown} <span class='kpi-unit'>{escape(unit)}</span></div>"
            f"<div class='kpi-delta'>{escape(delta)}</div>"
            "</div>"
        )

    @param.depends(
        "section",
        "year",
        "year_start",
        "year_end",
        "regions",
        "countries",
        "mix_only",
        "mix_mode",
        "map_indicator",
        "focus",
    )
    def chart_view(self):
        """Return the section. Repeat visits keep the same column and raise Skip.

        A year change then patches the figures that are already on the page
        instead of asking Panel to serialize a new document.
        """
        if self._in_view:
            raise Skip()
        self._in_view = True
        try:
            column = self.charts()
            if column is self._current:
                raise Skip()
            self._current = column
            return column
        finally:
            self._in_view = False

    def charts(self):
        if not self._region_filter():
            return self._empty_holder()
        try:
            if self.section == "Briefing":
                return self._briefing()
            if self.section == "Energy mix":
                return self._mix()
            if self.section == "Geography":
                return self._geography()
            if self.section == "Income and use":
                return self._income()
            if self.section == "Country profiles":
                return self._profiles()
            return self._ledger()
        except Exception as error:
            return self._empty(f"This section hit an error: {error}")

    def _empty_holder(self):
        if self._empty_layout is None:
            recover = pn.widgets.Button(name="Tick all regions", width=160)
            recover.on_click(self._restore_regions)
            self._empty_layout = pn.Column(
                self._empty(
                    "Every region box on the left is empty, so there is nothing to draw. "
                    "Tick Africa, Asia, Europe, Latin America, North America, or Oceania, "
                    "or tick Only the 79-country source mix to draw those countries on their own."
                ),
                recover,
            )
        return self._empty_layout

    def _empty(self, message):
        return pn.pane.HTML(f"<div class='empty'>{escape(message)}</div>")

    def _note(self, message):
        return pn.pane.HTML(f"<p class='hint'>{escape(message)}</p>")

    def _reading(self, message):
        return pn.pane.HTML(f"<div class='reading'>{escape(message)}</div>")

    def _question(self, text):
        return pn.pane.HTML(f"<h2 class='question'>{escape(text)}</h2>")

    def _show(self, plot, height=460):
        if plot is None:
            return self._empty("Nothing to draw for this filter and year.")
        return pn.pane.HoloViews(plot, sizing_mode="stretch_width", height=height, margin=(0, 0, 8, 0))

    def _mix_totals(self, year, isos):
        part = self.frame[(self.frame["year"] == year) & self.frame["iso_code"].isin(isos) & self.frame["has_source_mix"]]
        return {label: float(part[CONSUMPTION_COLUMNS[key]].sum()) for key, label in SOURCES}

    def _briefing(self):
        mix = self._frame(mix=True, ignore_pins=False)
        both = set.intersection(*[self._paired_isos(mix, column, self.year_start, self.year_end) for _key, _label, column in [(k, lab, CONSUMPTION_COLUMNS[k]) for k, lab in SOURCES]]) if len(mix) else set()
        start_totals = self._mix_totals(self.year_start, both)
        end_totals = self._mix_totals(self.year_end, both)
        mix_text = mix_reading(start_totals, end_totals, self.year_start, self.year_end, len(both))
        geo = geography_reading(self._frame(year=self.year), INDICATORS[self.map_indicator], self.year)
        income_year = min(self.year, 2022)
        income_text = income_reading(self._frame(year=income_year), income_year)
        names = self._profile_names()
        profile_text = profile_reading(
            self._low_carbon_change(names), self.year_start, self.year_end, self._all_mix_change()
        )
        cards = [
            ("Energy mix", mix_text),
            ("Geography", geo),
            ("Income and use", income_text),
            ("Country profiles", profile_text),
        ]
        body = ["<div class='brief-grid'>"]
        for title, text in cards:
            body.append(
                "<section class='brief-card'>"
                f"<div class='go'>{escape(title)}</div>"
                f"<h3>{escape(QUESTIONS[title])}</h3>"
                f"<p>{escape(text)}</p>"
                "</section>"
            )
        body.append("</div>")
        return pn.Column(
            self._note("Start with the four questions. Each section is built to investigate one of them. The sentences follow the filters."),
            pn.pane.HTML("".join(body)),
            self._note("Play steps the snapshot year through the comparison window. The box-select tool on the income chart brushes countries into the histogram. Click a country on the map to pin it."),
        )

    def _mix(self):
        mix = self._frame(mix=True)
        both = set.intersection(
            *[self._paired_isos(mix, CONSUMPTION_COLUMNS[key], self.year_start, self.year_end) for key, _label in SOURCES]
        ) if len(mix) else set()
        start_totals = self._mix_totals(self.year_start, both)
        end_totals = self._mix_totals(self.year_end, both)
        reading = f"<div class='reading'>{escape(mix_reading(start_totals, end_totals, self.year_start, self.year_end, len(both)))}</div>"
        scope = (tuple(self._region_filter()), tuple(self.countries), self.mix_only)
        area_key = (self.year_start, self.year_end, self.mix_mode, scope)
        snap_key = (self.year, scope)
        if self._mix_layout is None:
            self._mix_reading = pn.pane.HTML(reading)
            self._mix_area_slot = pn.Column(sizing_mode="stretch_width")
            self._mix_heat_slot = pn.Column(sizing_mode="stretch_width")
            self._mix_tree_slot = pn.Column(sizing_mode="stretch_width")
            self._mix_layout = pn.Column(
                self._question(QUESTIONS["Energy mix"]),
                self._note("The area uses one set of countries, those with a source mix at both ends of the window. Switch absolute energy and share. Click a source in the legend to hide it. The heatmap and the treemap use the snapshot year."),
                self._mix_reading,
                self._mix_area_slot,
                pn.Row(
                    pn.Column(self._note("Energy-weighted share by source. Regions, unless the filter leaves 12 or fewer countries."), self._mix_heat_slot, sizing_mode="stretch_width"),
                    pn.Column(self._note("Area is primary energy in the snapshot year, not the share. The largest consumers dominate."), self._mix_tree_slot, sizing_mode="stretch_width"),
                    sizing_mode="stretch_width",
                    css_classes=["split"],
                ),
            )
        else:
            self._mix_reading.object = reading
        if self._mix_keys.get("area") != area_key:
            annual = self._annual(both)
            mode = "share" if self.mix_mode == "Share of the mix" else "absolute"
            annual = self._as_share(annual) if mode == "share" else annual
            chart = stacked_mix(annual, mode) if not annual.empty else None
            self._mix_area_slot[:] = [self._show(chart, 460)]
            self._mix_keys["area"] = area_key
        if self._mix_keys.get("snap") != snap_key:
            self._mix_heat_slot[:] = [self._show(self._heatmap(), 420)]
            self._mix_tree_slot[:] = [self._show(consumption_treemap(self._frame(year=self.year)), 420)]
            self._mix_keys["snap"] = snap_key
        return self._mix_layout

    def _as_share(self, annual: pd.DataFrame) -> pd.DataFrame:
        if annual.empty:
            return annual
        indexed = annual.set_index("year")
        totals = indexed[SOURCE_NAMES].sum(axis=1)
        shares = indexed[SOURCE_NAMES].div(totals.where(totals > 0), axis=0).mul(100)
        return shares.dropna(how="any").reset_index()

    def _annual(self, isos: set[str]) -> pd.DataFrame:
        part = self.frame[self.frame["iso_code"].isin(isos) & self.frame["year"].between(self.year_start, self.year_end)]
        if part.empty:
            return pd.DataFrame()
        grouped = part.groupby("year")[[CONSUMPTION_COLUMNS[key] for key, _label in SOURCES]].sum()
        grouped = grouped.rename(columns={CONSUMPTION_COLUMNS[key]: label for key, label in SOURCES})
        grouped = grouped.reset_index()
        return grouped

    def _heatmap(self):
        snap = self._frame(year=self.year, mix=True)
        if snap.empty:
            return None
        if snap["country"].nunique() <= 12:
            groups = self._group_shares(snap, "country")
        else:
            groups = self._group_shares(snap, "region")
        return source_heatmap(groups)

    def _group_shares(self, snap: pd.DataFrame, key: str) -> pd.DataFrame:
        rows = []
        grouped = snap.groupby(key, sort=False)
        order = snap.groupby(key)["primary_energy_consumption"].sum().sort_values(ascending=False).index.tolist()
        for name in order:
            part = grouped.get_group(name)
            total = float(part["primary_energy_consumption"].sum())
            if total <= 0:
                continue
            for source_key, label in SOURCES:
                rows.append(
                    {
                        "group": name,
                        "source": label,
                        "share": round(100 * float(part[CONSUMPTION_COLUMNS[source_key]].sum()) / total, 2),
                    }
                )
        frame = pd.DataFrame(rows)
        if frame.empty:
            return frame
        frame["group"] = pd.Categorical(frame["group"], [name for name in order if name in set(frame["group"])], ordered=True)
        frame["source"] = pd.Categorical(frame["source"], SOURCE_NAMES, ordered=True)
        return frame

    def _geography(self):
        spec = INDICATORS[self.map_indicator]
        if self._geo_layout is None:
            self._geo_map = LiveMap(self.rings, self.meta, self._pin_iso)
            self._geo_violin = LiveViolin()
            self._geo_blurb = pn.pane.HTML("")
            self._geo_reading = pn.pane.HTML("")
            self._geo_layout = pn.Column(
                self._question(QUESTIONS["Geography"]),
                self._geo_blurb,
                self._geo_reading,
                pn.pane.Bokeh(self._geo_map.figure, sizing_mode="stretch_width", margin=(0, 0, 8, 0)),
                self._note("Each violin is the distribution of countries in that region, not the energy-weighted average in the sentence above. Regions with fewer than three countries are left out."),
                pn.pane.Bokeh(self._geo_violin.figure, sizing_mode="stretch_width", height=460, margin=(0, 0, 8, 0)),
            )
        snap = self._frame(year=self.year)
        column = spec["column"]
        present = snap.dropna(subset=[column])
        values = {iso: float(amount) for iso, amount in zip(present["iso_code"], present[column])}
        filtered = set(self._meta()["iso_code"])
        roles = {iso: "valued" if iso in values else "missing" for iso in filtered}
        blurb = spec["blurb"] + " The map opens on the ticked regions. Zoom out from the toolbar to see the rest of the world, and reset to come back to the selection. Drag to move. Click a colored or gray country to pin it. Paper-gray countries are outside the filter; warmer gray means the filter includes them but the value is unpublished. Singapore and Hong Kong are drawn as diamonds because the 1:110m coastline has no polygon for them."
        self._geo_blurb.object = f"<p class='hint'>{escape(blurb)}</p>"
        self._geo_reading.object = f"<div class='reading'>{escape(geography_reading(snap, spec, self.year))}</div>"
        self._geo_map.apply(roles, values, spec, filtered)
        self._geo_violin.apply(snap, column, spec["unit"])
        return self._geo_layout

    def _pin_iso(self, iso: str):
        name = self.name_by_iso.get(iso)
        if not name:
            return
        current = list(self.countries)
        if name in current:
            current = [item for item in current if item != name]
        else:
            current = current + [name]
        self.countries = current

    def _income(self):
        if self.year_start > 2022:
            return pn.Column(
                self._question(QUESTIONS["Income and use"]),
                self._empty("GDP per person in this dataset ends in 2022. Move the comparison window back to include 2022 or earlier."),
            )
        income_year = min(self.year, 2022)
        note = "Drag a box around bubbles. The histogram becomes the carbon intensity of the countries inside the box. Reset on the toolbar clears the brush. Both axes are logarithmic. Bubble area grows with population."
        if income_year != self.year:
            note = f"The snapshot is {self.year}, and GDP stops in 2022, so this chart uses {income_year}. " + note
        data = self._frame(year=income_year)
        built = income_points(data)
        if built[0] is None:
            return pn.Column(self._question(QUESTIONS["Income and use"]), self._empty("Not enough countries have both GDP and energy use."))
        linked, pipe, full, linker = built
        self._income_linker = linker

        def histogram(selection):
            frame = self._as_frame(selection)
            if frame is None or frame.empty:
                frame = full
            brushed = frame if len(frame) < len(full) else None
            plot = carbon_histogram(frame)
            return pn.Column(self._reading(income_reading(full, income_year, brushed)), self._show(plot, 480))

        return pn.Column(
            self._question(QUESTIONS["Income and use"]),
            self._note(note),
            pn.FlexBox(
                self._show(linked, 500),
                pn.bind(histogram, pipe),
                sizing_mode="stretch_width",
            ),
        )

    def _as_frame(self, selection):
        if isinstance(selection, pd.DataFrame):
            return selection
        if isinstance(selection, dict):
            try:
                return pd.DataFrame(selection)
            except ValueError:
                return None
        return None

    def _profile_names(self):
        meta = self._meta(ignore_pins=not bool(self.countries))
        mix_names = set(meta.loc[meta["publishes_mix"], "country"])
        if self.countries:
            names = [name for name in self.countries if name in mix_names]
        else:
            allowed = set(meta["country"])
            names = [name for name in DEFAULT_COUNTRIES if name in allowed]
        if len(names) > 8:
            snap = self.frame[(self.frame["year"] == self.year) & self.frame["country"].isin(names)]
            ranked = snap.sort_values("primary_energy_consumption", ascending=False)["country"].tolist()
            names = [name for name in ranked if name in names][:8]
            self._truncated = True
        else:
            self._truncated = False
        return names

    def _sync_focus(self, names):
        if not names:
            return
        current = list(self.param.focus.objects)
        if current == list(names) and self.focus in names:
            return
        if self.focus not in names:
            self.param.focus.objects = list(dict.fromkeys([*current, *names]))
            self.focus = names[0]
        self.param.focus.objects = list(names)

    def _all_mix_change(self):
        names = self._frame(mix=True, ignore_pins=True)["country"].unique().tolist()
        return self._low_carbon_change(names)

    def _low_carbon_change(self, names):
        data = self.frame[self.frame["country"].isin(names) & self.frame["has_source_mix"]]
        columns = ["country", "low_carbon_share_energy", "primary_energy_consumption"]
        start = data.loc[data["year"] == self.year_start, columns]
        end = data.loc[data["year"] == self.year_end, columns]
        merged = start.merge(end, on="country", suffixes=("_start", "_end")).dropna(
            subset=["low_carbon_share_energy_start", "low_carbon_share_energy_end"]
        )
        merged = merged.rename(
            columns={
                "low_carbon_share_energy_start": "start",
                "low_carbon_share_energy_end": "end",
                "primary_energy_consumption_start": "start_twh",
                "primary_energy_consumption_end": "end_twh",
            }
        )
        merged["change"] = merged["end"] - merged["start"]
        order = {name: index for index, name in enumerate(names)}
        merged["order"] = merged["country"].map(order)
        return merged.sort_values("order").drop(columns="order")

    def _profiles(self):
        names = self._profile_names()
        self._sync_focus(names)
        if not names:
            if self._profile_empty is None:
                self._profile_empty = pn.Column(
                    self._question(QUESTIONS["Country profiles"]),
                    self._empty("None of the countries in this filter publish a source mix. Clear the source-mix restriction or pin a country marked “mix”."),
                )
            return self._profile_empty
        snap = self.frame[(self.frame["year"] == self.year) & self.frame["country"].isin(names) & self.frame["has_source_mix"]].copy()
        snap["country"] = pd.Categorical(snap["country"], names, ordered=True)
        snap = snap.sort_values("country")
        wide = pd.DataFrame({"country": snap["country"].astype(str)})
        for key, label in SOURCES:
            wide[label] = snap[CONSUMPTION_COLUMNS[key]].to_numpy()
        change = self._low_carbon_change(names)
        wider = self._all_mix_change()
        focus_rows = snap[snap["country"].astype(str) == self.focus]
        diagram = sankey_mix(focus_rows.iloc[0], {label: CONSUMPTION_COLUMNS[key] for key, label in SOURCES}) if len(focus_rows) else None
        hint = "With no countries pinned, the chart starts from China, the United States, India, Germany, Brazil, and Norway, dropped if a region filter excludes them. Pin a set to replace that."
        if self._truncated:
            hint += " More than eight countries are pinned; the chart keeps the eight with the most primary energy in the snapshot year."
        background = self._frame(year=self.year, mix=True, ignore_pins=True)
        page_key = (
            self.year,
            self.year_start,
            self.year_end,
            tuple(self._region_filter()),
            tuple(self.countries),
            self.mix_only,
            tuple(names),
        )
        sankey_key = (self.focus, self.year, tuple(names))
        sankey_note = f"Where {self.focus}'s primary energy goes in {self.year}, in terawatt-hours."
        slope_note = f"Low-carbon share at {self.year_start} and {self.year_end}. A falling line can be a closed nuclear fleet, not only a failed renewable build."
        if self._profile_layout is None:
            self._profile_hint = self._note(hint)
            self._profile_reading = self._reading(profile_reading(change, self.year_start, self.year_end, wider))
            self._profile_parallel = pn.Column(sizing_mode="stretch_width")
            self._profile_sankey_note = self._note(sankey_note)
            self._profile_sankey = pn.Column(sizing_mode="stretch_width")
            self._profile_slope_note = self._note(slope_note)
            self._profile_slope = pn.Column(sizing_mode="stretch_width")
            self._profile_gap = pn.Column(sizing_mode="stretch_width")
            self._profile_layout = pn.Column(
                self._question(QUESTIONS["Country profiles"]),
                self._profile_hint,
                self._profile_reading,
                self._note("One bar for each source, from coal to wind. Each bar is divided into the countries on this page. The height of a segment is that country's consumption of the source, in terawatt-hours. A very small amount is drawn thicker than its true size so it stays visible, and the hover has the real number."),
                self._profile_parallel,
                pn.Row(
                    pn.Column(self._profile_sankey_note, self._profile_sankey, sizing_mode="stretch_width"),
                    pn.Column(self._profile_slope_note, self._profile_slope, sizing_mode="stretch_width"),
                    sizing_mode="stretch_width",
                    css_classes=["split"],
                ),
                self._note("Gray points are every source-mix country in the selected regions. Colored points are the countries on this page. The dashed line is where the two renewable shares would match. Points above it have a cleaner electricity mix than primary mix. The two percentages use different accounting; the ledger explains the substitution method."),
                self._profile_gap,
            )
        else:
            self._profile_hint.object = f"<p class='hint'>{escape(hint)}</p>"
            self._profile_reading.object = f"<div class='reading'>{escape(profile_reading(change, self.year_start, self.year_end, wider))}</div>"
            self._profile_sankey_note.object = f"<p class='hint'>{escape(sankey_note)}</p>"
            self._profile_slope_note.object = f"<p class='hint'>{escape(slope_note)}</p>"
        if self._profile_keys.get("page") != page_key:
            bars = stacked_share_bars(wide.dropna())
            self._profile_parallel[:] = [self._show(bars, 460 if bars is None else int(bars.opts.get("plot").kwargs.get("height", 460)) + 24)]
            self._profile_slope[:] = [self._show(slope_chart(change, self.year_start, self.year_end), 460)]
            self._profile_gap[:] = [self._show(gap_scatter(background, snap), 460)]
            self._profile_keys["page"] = page_key
        if self._profile_keys.get("sankey") != sankey_key:
            self._profile_sankey[:] = [self._show(diagram, 460)]
            self._profile_keys["sankey"] = sankey_key
        return self._profile_layout

    def _ledger(self):
        snap = self._frame(year=self.year).copy()
        table = pd.DataFrame(
            {
                "Country": snap["country"],
                "Region": snap["region"],
                "Income band": snap["income_band"],
                "Source mix": snap["has_source_mix"].map({True: "Yes", False: "No"}),
                "Primary energy (TWh)": snap["primary_energy_consumption"].round(1),
                "Fossil share (%)": snap["fossil_share_energy"].round(1),
                "Low-carbon share (%)": snap["low_carbon_share_energy"].round(1),
                "Renewable electricity (%)": snap["renewables_share_elec"].round(1),
                "Carbon intensity": snap["carbon_intensity_elec"].round(1),
                "Energy per person (kWh)": snap["energy_per_capita"].round(0),
                "GDP per person": snap["gdp_per_capita"].round(0),
            }
        ).sort_values("Primary energy (TWh)", ascending=False, na_position="last")
        note = f"This is the snapshot for {self.year}, under the same filters as the charts. Type in a column header to search. Blank cells were unpublished, not zero."
        if self._ledger_layout is None:
            self._ledger_note = self._note(note)
            self._ledger_table = pn.widgets.Tabulator(
                table,
                pagination="local",
                page_size=12,
                header_filters=True,
                sizing_mode="stretch_width",
                height=480,
                show_index=False,
                theme="simple",
                sorters=[],
            )
            self._ledger_layout = pn.Column(
                self._question("What was done to the data, and what are the exact figures?"),
                self._ledger_note,
                self._ledger_table,
                pn.pane.Markdown(self._methods(), css_classes=["methods"], sizing_mode="stretch_width"),
            )
        else:
            self._ledger_note.object = f"<p class='hint'>{escape(note)}</p>"
            self._ledger_table.value = table
        return self._ledger_layout

    def _methods(self) -> str:
        report = self.report
        mix_share = report.get("mix_share_of_summed_primary_2022")
        return f"""
## Source

The energy figures come from the [Our World in Data energy dataset](https://ourworldindata.org/energy), file `owid-energy-data.csv`, Creative Commons BY 4.0. OWID compiles the Energy Institute Statistical Review of World Energy (2025) for the source mix, Ember for electricity generation and lifecycle carbon intensity, the U.S. Energy Information Administration for wider primary-energy totals, and the Maddison Project Database 2023 for GDP in 2011 international dollars. Population is OWID's composite series. The codebook shipped with this project is `data/reference/owid-energy-codebook.csv`. The raw file's SHA-256 is `{report.get("raw_sha256", "")}`.

Regions follow UN M.49, from the ISO table in `data/reference/unsd-m49.csv`. The Americas are split into North America and Latin America. Coastlines are Natural Earth 1:110 million, public domain. Geographic centers for states with no polygon at that scale, including Singapore and Hong Kong, come from Natural Earth 1:50 million.

## What the cleaning does

The prepared table has **{report.get("country_rows")} country-years**, **{report.get("countries")} countries**, and **{report.get("mix_countries")} countries with a complete source mix**. In 2022 those {report.get("mix_countries")} countries account for **{mix_share}%** of the primary energy summed across countries in the table ({report.get("mix_primary_twh_2022")} of {report.get("primary_twh_2022")} TWh).

- Aggregates are removed. World, continents, income groups, and historical states such as the USSR have no ISO country code, so they cannot be mixed with countries.
- The window is {report.get("year_min")}–{report.get("year_max")}. GDP per person is available through {report.get("gdp_year_max")}.
- Missing primary energy, GDP, electricity, and source shares stay missing. They are not filled with zero.
- A source mix counts only when all nine shares are present and sum to 100 within one point. Inside that mix, a blank consumption cell is filled with zero because the shares already allocate the total. Outside it, consumption stays blank. {report.get("missing_consumption_cells_inside_mix")} consumption cells inside the mix were blank.
- GDP per person is Maddison GDP divided by population. The income bands (under $5,000, $5,000–$15,000, $15,000–$30,000, over $30,000, in 2011 international dollars) are bins for this project. They are not World Bank income groups.
- The renewables gap is the renewable share of electricity minus the renewable share of primary energy, stored only when both exist.
- Countries with neither primary energy nor electricity anywhere in the window are dropped. Antarctica and the Netherlands Antilles are not in the panel.

## How to read the units

Primary energy is in terawatt-hours under the **substitution method**. Nuclear, hydro, solar, and wind are counted as the fossil energy that would have been needed to generate the same electricity, not as the electricity itself. That makes those sources larger in the primary mix than a count of joules in the electricity would. Electricity shares from Ember are actual generation shares. A country can therefore show a much higher renewable share of electricity than of primary energy for two reasons at once: oil used in transport never enters the power mix, and the substitution method changes the denominator. The gap chart is still useful. It is not a like-for-like subtraction.

Carbon intensity is lifecycle grams of CO₂ equivalent per kilowatt-hour of electricity, not per unit of all energy.

Region totals on the mix charts are only the source-mix countries in that region. Africa's figure is Algeria, Egypt, Morocco, and South Africa, not the continent.

Sums of countries sit a little below OWID's own World row. International aviation and shipping, and statistical differences, are in the World row and not in any country.
"""
