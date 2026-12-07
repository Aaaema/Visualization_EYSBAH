"""Chart helpers and the sentence that compares a share with an amount."""

import pandas as pd

from energy_atlas.charts import parallel_shares, squarify, stacked_mix, stacked_share_bars
from energy_atlas.constants import SOURCE_NAMES
from energy_atlas.readings import mix_reading


def test_squarify_preserves_area():
    values = [40, 25, 20, 10, 5]
    rectangles = squarify(values, 0, 0, 100, 50)
    assert len(rectangles) == len(values)
    area = sum(width * height for _x, _y, width, height in rectangles)
    assert abs(area - 100 * 50) < 1e-6
    assert all(width > 0 and height > 0 for _x, _y, width, height in rectangles)


def _tooltip_fields(tooltips):
    import re

    fields = []
    for _label, template in tooltips:
        fields.extend(re.findall(r"@\{?([A-Za-z0-9_]+)\}?", template))
    return [field for field in fields if not field.startswith("$")]


def _figures(element):
    import holoviews as hv

    hv.extension("bokeh")
    figure = hv.render(element, backend="bokeh")
    found = []

    def walk(node, seen):
        if id(node) in seen:
            return
        seen.add(id(node))
        if hasattr(node, "renderers") and hasattr(node, "tools"):
            found.append(node)
        for child in getattr(node, "children", None) or []:
            walk(child, seen)

    walk(figure, set())
    return found or [figure]


def assert_hover_fields_resolve(element):
    from bokeh.models import HoverTool

    figures = _figures(element)
    hovers = [tool for figure in figures for tool in figure.tools if isinstance(tool, HoverTool)]
    assert hovers, "chart has no hover"
    for figure in figures:
        for tool in [item for item in figure.tools if isinstance(item, HoverTool)]:
            fields = _tooltip_fields(tool.tooltips)
            renderers = tool.renderers or [renderer for renderer in figure.renderers if hasattr(renderer, "data_source")]
            assert renderers, "hover is not attached to a mark"
            for renderer in renderers:
                if renderer.__class__.__name__ == "GraphRenderer":
                    policy = renderer.inspection_policy.__class__.__name__
                    source = renderer.node_renderer.data_source if policy == "NodesOnly" else renderer.edge_renderer.data_source
                    columns = set(source.data)
                else:
                    columns = set(renderer.data_source.data)
                missing = [field for field in fields if field not in columns]
                assert not missing, f"{renderer.__class__.__name__} hover asks for {missing}, has {sorted(columns)}"


def test_every_chart_hover_uses_columns_the_mark_has():
    import pandas as pd

    from energy_atlas.charts import (
        carbon_histogram,
        consumption_treemap,
        gap_scatter,
        income_points,
        parallel_shares,
        sankey_mix,
        stacked_share_bars,
        slope_chart,
        source_heatmap,
        violin_by_region,
        world_map,
    )
    from energy_atlas.constants import CONSUMPTION_COLUMNS, SOURCES

    frame = pd.read_csv("data/processed/country_year.csv")
    snap = frame[frame["year"] == 2022].copy()
    rows = [
        {"group": region, "source": source, "share": 10}
        for region in ["Africa", "Asia", "Europe"]
        for source in SOURCE_NAMES
    ]
    assert_hover_fields_resolve(source_heatmap(pd.DataFrame(rows)))
    assert_hover_fields_resolve(consumption_treemap(snap.head(20)))
    records = {
        "valued": [{"x": [0, 1, 1, 0], "y": [0, 0, 1, 1], "iso": "NOR", "country": "Norway", "region": "Europe", "value": 12.0}],
        "missing": [{"x": [2, 3, 3, 2], "y": [0, 0, 1, 1], "iso": "XXX", "country": "X", "region": "Asia", "note": "No published value this year"}],
        "outside": [{"x": [4, 5, 5, 4], "y": [0, 0, 1, 1], "iso": "YYY", "country": "Y", "region": "Africa", "note": "Outside the current filter"}],
    }
    overlay, _streams = world_map(
        records,
        {"cmap": ["#fff", "#000"], "clim": (0, 100), "unit": "gCO2"},
        {"valued": ["NOR"], "missing": ["XXX"], "outside": ["YYY"]},
    )
    assert_hover_fields_resolve(overlay)
    violin = violin_by_region(snap, "carbon_intensity_elec", "gCO₂e/kWh")
    assert_hover_fields_resolve(violin)
    figure = _figures(violin)[0]
    from bokeh.models import HoverTool

    hover = next(tool for tool in figure.tools if isinstance(tool, HoverTool))
    regions = list(hover.renderers[0].data_source.data["region"])
    assert "Asia" in regions
    assert all(isinstance(value, str) for value in regions)
    assert "???" not in regions
    linked, _pipe, _full, _linker = income_points(snap)
    assert_hover_fields_resolve(linked)
    assert_hover_fields_resolve(carbon_histogram(snap.dropna(subset=["carbon_intensity_elec", "energy_per_capita"])))
    wide = pd.DataFrame({"country": ["Norway", "China"], **{name: [20.0, 10.0] for name in SOURCE_NAMES}})
    assert_hover_fields_resolve(parallel_shares(wide))
    assert_hover_fields_resolve(stacked_share_bars(wide))
    row = snap[snap["country"] == "Norway"].iloc[0]
    diagram = sankey_mix(row, {label: CONSUMPTION_COLUMNS[key] for key, label in SOURCES})
    assert_hover_fields_resolve(diagram)
    sankey = _figures(diagram)[0]
    node_data = next(renderer.node_renderer.data_source.data for renderer in sankey.renderers if renderer.__class__.__name__ == "GraphRenderer")
    assert "Norway" in list(node_data["label"])
    assert all(amount > 0 for amount in node_data["amount"])
    change = pd.DataFrame({"country": ["Norway", "China"], "start": [40.0, 10.0], "end": [50.0, 20.0]})
    assert_hover_fields_resolve(slope_chart(change, 1990, 2022))
    background = snap.dropna(subset=["renewables_share_energy", "renewables_share_elec"]).head(40)
    highlighted = snap[snap["country"].isin(["Norway", "China"])]
    assert_hover_fields_resolve(gap_scatter(background, highlighted))


def test_stacked_area_hover_reads_each_source():
    import holoviews as hv
    from bokeh.models import HoverTool

    hv.extension("bokeh")
    frame = pd.DataFrame({"year": [2010, 2012], **{name: [10.0, 20.0] for name in SOURCE_NAMES}})
    figure = hv.render(stacked_mix(frame, "absolute"), backend="bokeh")
    hovers = [tool for tool in figure.tools if isinstance(tool, HoverTool)]
    assert len(hovers) == 1
    labels = [label for label, _tip in hovers[0].tooltips]
    assert "Year" in labels
    assert "Coal" in labels
    assert "Baseline" not in labels
    data = hovers[0].renderers[0].data_source.data
    assert list(data["year"]) == [2010, 2012]
    assert list(data["Coal"]) == [10.0, 20.0]


def test_stacked_area_keeps_a_zero_baseline():
    frame = pd.DataFrame({"year": [1990, 1991], **{name: [10.0, 12.0] for name in SOURCE_NAMES}})
    chart = stacked_mix(frame, "absolute")
    options = chart.opts.get("plot").kwargs
    assert options["ylim"][0] == 0
    assert options["ylim"][1] > 100
    assert "wheel_zoom" not in options["tools"]


def test_dateline_islands_stay_a_small_frame():
    from energy_atlas.charts import map_limits

    records = {
        "valued": [
            {"x": [178.6, 180.0, 180.0, 178.6], "y": [-17, -17, -16, -16]},
            {"x": [-180.0, -179.8, -179.8, -180.0], "y": [-16.6, -16.6, -16.0, -16.0]},
        ],
        "missing": [],
        "outside": [{"x": [-20, 40, 40, -20], "y": [-30, -30, 30, 30]}],
    }
    (x0, x1), (y0, y1) = map_limits(records)
    assert x1 - x0 < 30
    assert y1 - y0 < 30
    assert x0 > 150


def test_map_ignores_countries_outside_the_filter():
    from energy_atlas.charts import map_limits

    records = {
        "valued": [{"x": [10, 30, 30, 10], "y": [30, 30, 45, 45]}],
        "missing": [],
        "outside": [{"x": [-120, -70, -70, -120], "y": [10, 10, 50, 50]}],
    }
    (x0, x1), _y = map_limits(records)
    assert x0 > -10
    assert x1 < 60


def test_charts_zoom_from_the_toolbar_not_the_scroll_wheel():
    import holoviews as hv
    from bokeh.models import WheelZoomTool, ZoomInTool, ZoomOutTool

    hv.extension("bokeh")
    frame = pd.DataFrame({"year": [2010, 2012], **{name: [10.0, 20.0] for name in SOURCE_NAMES}})
    figure = hv.render(stacked_mix(frame, "absolute"), backend="bokeh")
    assert any(isinstance(tool, ZoomInTool) for tool in figure.tools)
    assert any(isinstance(tool, ZoomOutTool) for tool in figure.tools)
    assert not any(isinstance(tool, WheelZoomTool) for tool in figure.tools)
    assert figure.toolbar.active_scroll is None


def test_country_mix_stacks_countries_within_each_source():
    wide = pd.DataFrame({"country": ["Norway", "China"], **{name: [20.0, 80.0] for name in SOURCE_NAMES}})
    chart = stacked_share_bars(wide)
    figure = _figures(chart)[0]
    factors = [str(factor) for factor in figure.x_range.factors]
    assert factors[0] == "Coal"
    assert factors[-1] == "Wind"
    assert factors == list(SOURCE_NAMES)
    bars = next(renderer for renderer in figure.renderers if renderer.glyph.__class__.__name__ == "VBar")
    data = bars.data_source.data
    coal = sorted(
        (
            (
                str(country),
                float(bottom),
                float(top),
                float(amount),
            )
            for country, bottom, top, amount, source in zip(
                data["country"],
                data["bottom"],
                data["top"],
                data["terawatt_hours"],
                data["source"],
            )
            if source == "Coal"
        ),
        key=lambda item: item[1],
    )
    assert [country for country, _bottom, _top, _amount in coal] == ["Norway", "China"]
    assert coal[0][1] == 0
    assert coal[0][3] == 20
    assert abs((coal[0][2] - coal[0][1]) - coal[0][3]) < 1e-6
    assert abs(coal[1][1] - coal[0][2]) < 1e-6
    assert coal[1][3] == 80
    assert figure.y_range.start == 0


def test_tiny_positive_segment_stays_visible_and_tooltip_keeps_real_terawatt_hours():
    from bokeh.models import HoverTool, LogScale

    from energy_atlas.constants import COUNTRY_PALETTE

    wide = pd.DataFrame(
        {
            "country": ["Norway", "China"],
            **{name: [0.01, 10_000.0] for name in SOURCE_NAMES},
        }
    )
    wide["Wind"] = [0.02, 0.03]
    wide["Oil"] = [0.0, 10_000.0]
    chart = stacked_share_bars(wide)
    figure = _figures(chart)[0]
    assert not isinstance(figure.y_scale, LogScale)
    factors = [str(factor) for factor in figure.x_range.factors]
    assert factors == list(SOURCE_NAMES)
    bars = next(renderer for renderer in figure.renderers if renderer.glyph.__class__.__name__ == "VBar")
    mapper = bars.glyph.fill_color.transform
    assert list(mapper.factors) == ["Norway", "China"]
    assert list(mapper.palette)[:2] == COUNTRY_PALETTE[:2]
    data = bars.data_source.data
    inner = figure.height - figure.min_border_top - figure.min_border_bottom
    axis = figure.y_range.end - figure.y_range.start
    hover = next(tool for tool in figure.tools if isinstance(tool, HoverTool))
    templates = " ".join(tip for _label, tip in hover.tooltips)
    assert "reading" in templates
    assert "drawn" not in templates

    def segments(source):
        found = []
        for country, bottom, top, amount, reading, name in zip(
            data["country"],
            data["bottom"],
            data["top"],
            data["terawatt_hours"],
            data["reading"],
            data["source"],
        ):
            if name == source:
                found.append((str(country), float(bottom), float(top), float(amount), str(reading)))
        return sorted(found, key=lambda item: item[1])

    coal = segments("Coal")
    assert [country for country, *_rest in coal] == ["Norway", "China"]
    norway, china = coal
    assert norway[3] == 0.01
    assert "0.01" in norway[4]
    assert "drawn" not in norway[4]
    norway_pixels = (norway[2] - norway[1]) / axis * inner
    assert norway_pixels >= 7.5
    assert abs(norway_pixels - 8) < 0.6
    assert norway[2] - norway[1] > norway[3]
    assert abs((china[2] - china[1]) - china[3]) < 1e-6
    assert china[3] == 10_000
    assert "10,000.0" in china[4]
    assert abs(china[1] - norway[2]) < 1e-6
    wind = segments("Wind")
    assert [country for country, *_rest in wind] == ["Norway", "China"]
    for country, bottom, top, amount, reading in wind:
        pixels = (top - bottom) / axis * inner
        assert pixels >= 7.5
        assert abs(pixels - 8) < 0.6
        assert amount < 1
        assert reading in {"0.02", "0.03"}
        assert f"{amount:.2f}" == reading
    oil = segments("Oil")
    assert [country for country, *_rest in oil] == ["China"]


def test_country_profile_note_explains_thickened_segments():
    from energy_atlas.dashboard import Atlas

    atlas = Atlas()
    atlas.section = "Country profiles"
    page = atlas._current if atlas._current is not None else atlas.charts()
    texts = []

    def walk(node):
        text = getattr(node, "object", None)
        if isinstance(text, str):
            texts.append(text)
        for child in getattr(node, "objects", None) or []:
            walk(child)

    walk(page)
    joined = "\n".join(texts)
    assert "drawn thicker than its true size" in joined
    assert "so it stays visible" in joined
    assert "the hover has the real number" in joined


def test_parallel_coordinates_stay_on_a_shared_scale():
    wide = pd.DataFrame({"country": ["Norway"], **{name: [20.0] for name in SOURCE_NAMES}})
    chart = parallel_shares(wide)
    options = chart.opts.get("plot").kwargs
    assert options["ylim"] == (0, 100)
    assert "wheel_zoom" not in options["tools"]


def test_mix_filter_follows_the_checkbox_label():
    from energy_atlas.dashboard import Atlas

    atlas = Atlas()
    assert atlas._chart_pane.loading_indicator is True
    assert atlas._chart_pane.defer_load is True
    assert len(atlas.chart_view().objects) > 0
    atlas.mix_check.value = ["Only the 79-country source mix"]
    assert atlas.mix_only is True
    assert len(atlas._meta()) == 79
    atlas.mix_check.value = []
    assert atlas.mix_only is False
    assert len(atlas._meta()) > 79
    atlas.regions = []
    atlas.mix_check.value = ["Only the 79-country source mix"]
    assert list(atlas.regions) == []
    assert len(atlas._meta()) == 79
    assert "nothing to draw" not in atlas.charts().objects[0].object


def test_map_aspect_callback_is_sent_after_the_figure_is_rooted():
    from bokeh.document import Document
    from panel.io.state import set_curdoc

    from energy_atlas.dashboard import Atlas
    from energy_atlas.fast_figures import _ASPECT_JS

    assert "[0, 100, 400, 1000]" in _ASPECT_JS
    assert "requestAnimationFrame" not in _ASPECT_JS
    atlas = Atlas()
    document = Document()
    with set_curdoc(document):
        atlas.section = "Geography"
    live = atlas._geo_map
    assert live._window in live.figure.references()
    if live.figure.document is None:
        document.add_root(live.figure)
    assert live._window.document is document
    before = (float(live._window.data["x0"][0]), float(live._window.data["y1"][0]))
    seen: set[int] = set()
    for _ in range(6):
        fresh = [callback for callback in document.session_callbacks if id(callback) not in seen]
        if not fresh:
            break
        for callback in fresh:
            seen.add(id(callback))
            callback._callback()
    assert seen
    assert float(live._window.data["x0"][0]) == before[0]
    assert float(live._window.data["y1"][0]) == before[1]
    assert int(live._window.data["nonce"][0]) >= 1


def test_geography_year_recolors_the_same_map():
    import time

    from bokeh.models import HoverTool, WheelZoomTool, ZoomInTool, ZoomOutTool
    from param import Skip

    from energy_atlas.dashboard import Atlas

    atlas = Atlas()
    atlas.section = "Geography"
    column = atlas._current if atlas._current is not None else atlas.chart_view()
    figures = [pane.object for pane in column.objects if type(pane).__name__ == "Bokeh"]
    assert len(figures) == 2
    map_figure, violin = figures
    source = map_figure.renderers[0].data_source
    geometry = source.data["xs"]
    before = list(source.data["fill"])
    atlas.year = 2000
    try:
        atlas.chart_view()
    except Skip:
        pass
    assert source.data["xs"] is geometry
    assert list(source.data["fill"]) != before
    assert any(isinstance(tool, ZoomInTool) for tool in map_figure.tools)
    assert any(isinstance(tool, ZoomOutTool) for tool in map_figure.tools)
    assert not any(isinstance(tool, WheelZoomTool) for tool in map_figure.tools)
    assert map_figure.toolbar.active_scroll is None
    hovers = [tool for tool in violin.tools if isinstance(tool, HoverTool)]
    assert hovers
    fields = {field for tip in hovers[0].tooltips for field in [tip[1].split("{")[0].lstrip("@")]}
    for name in ("region", "countries", "median", "lower_quartile", "upper_quartile", "lowest", "highest"):
        assert name in fields
        assert name in violin.renderers[0].data_source.data
    world_height = map_figure.height
    world_aspect = (map_figure.x_range.end - map_figure.x_range.start) / (map_figure.y_range.end - map_figure.y_range.start)
    assert world_height < 420
    assert world_height > 300
    atlas.regions = ["Africa"]
    try:
        atlas.chart_view()
    except Skip:
        pass
    assert map_figure.x_range.start > -40
    assert map_figure.x_range.end < 80
    africa_aspect = (map_figure.x_range.end - map_figure.x_range.start) / (map_figure.y_range.end - map_figure.y_range.start)
    assert africa_aspect < world_aspect
    assert map_figure.height > world_height
    from bokeh.models import AllLabels

    x_axis = violin.xaxis[0] if isinstance(violin.xaxis, list) else violin.xaxis
    y_axis = violin.yaxis[0] if isinstance(violin.yaxis, list) else violin.yaxis
    assert x_axis.visible and y_axis.visible
    assert isinstance(x_axis.major_label_policy, AllLabels)
    assert isinstance(y_axis.major_label_policy, AllLabels)
    assert violin.min_border_bottom >= 70
    assert violin.min_border_left >= 70
    assert list(x_axis.major_label_overrides.values())
    inside = next(index for index, label in enumerate(source.data["label"]) if label != "Outside the current filter")
    source.selected.indices = [inside]
    assert atlas.countries
    started = time.perf_counter()
    for year in range(2016, 2024):
        atlas.year = year
        try:
            atlas.chart_view()
        except Skip:
            pass
    assert time.perf_counter() - started < 2.5


def test_mix_reading_flags_a_falling_share_with_rising_use():
    start = {"Coal": 50, "Oil": 30, "Gas": 10, "Nuclear": 5, "Hydro": 5, "Biofuels": 0, "Other renewables": 0, "Solar": 0, "Wind": 0}
    end = {"Coal": 80, "Oil": 40, "Gas": 20, "Nuclear": 8, "Hydro": 8, "Biofuels": 1, "Other renewables": 1, "Solar": 6, "Wind": 6}
    text = mix_reading(start, end, 1990, 2022, 79)
    assert "The share fell while the amount burned grew" in text
    assert "79" in text
