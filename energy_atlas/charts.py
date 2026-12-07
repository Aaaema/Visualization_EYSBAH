"""HoloViews and hvPlot charts. Each function returns an element or None."""

from __future__ import annotations

import numpy as np
import pandas as pd
import holoviews as hv
import hvplot.pandas  # registers the .hvplot accessor used for the heatmap, violin, and gap scatter
from bokeh.models import NumeralTickFormatter

from energy_atlas.constants import (
    COUNTRY_PALETTE,
    REGION_COLORS,
    REGIONS,
    SOURCE_COLORS,
    SOURCE_NAMES,
)
from energy_atlas.theme import parallel_hook, quiet_hook, style_hook, map_hook


def stack_hover_hook(plot, element):
    """Stacked areas are drawn as patches of x and y only.

    The default hover still asks for year, terawatt_hours, and Baseline, which
    are not columns of those patches, so Bokeh prints question marks. A single
    invisible line carries the real amount of every source at each year.
    """
    style_hook(plot, element)
    from bokeh.models import ColumnDataSource, HoverTool

    figure = plot.state
    figure.tools = [tool for tool in figure.tools if not isinstance(tool, HoverTool)]
    patches = [renderer for renderer in figure.renderers if renderer.glyph.__class__.__name__ == "Patch" and renderer.name]
    if not patches:
        return
    count = len(patches[0].data_source.data["x"]) // 2
    years = [int(value) for value in patches[0].data_source.data["x"][:count]]
    columns = {"year": years}
    for renderer in patches:
        xs = list(renderer.data_source.data["x"])
        ys = list(renderer.data_source.data["y"])
        half = len(xs) // 2
        baseline = ys[:half]
        top = list(reversed(ys[half:]))
        columns[renderer.name] = [float(high) - float(low) for high, low in zip(top, baseline)]
    columns["total"] = [sum(columns[renderer.name][index] for renderer in patches) for index in range(count)]
    source = ColumnDataSource(columns)
    line = figure.line("year", "total", source=source, line_alpha=0, hover_line_alpha=0)
    axis = figure.yaxis[0] if isinstance(figure.yaxis, list) else figure.yaxis
    ylabel = (axis.axis_label or "") if axis is not None else ""
    if "Share" in ylabel or "%" in ylabel:
        number = "0.0"
        suffix = "%"
    else:
        number = "0,0.0"
        suffix = " TWh"
    tooltips = [("Year", "@year{0}")]
    tooltips.extend((renderer.name, f"@{{{renderer.name}}}{{{number}}}{suffix}") for renderer in patches)
    tooltips.append(("Total", f"@total{{{number}}}{suffix}"))
    figure.add_tools(HoverTool(renderers=[line], mode="vline", tooltips=tooltips, attachment="vertical"))



def squarify(values: list[float], x: float, y: float, width: float, height: float) -> list[tuple[float, float, float, float]]:
    """Return rectangles (x, y, width, height) whose areas match `values`."""
    values = [float(value) for value in values]
    if not values:
        return []
    total = sum(values)
    if total <= 0 or width <= 0 or height <= 0:
        return [(x, y, 0.0, 0.0) for _ in values]
    sizes = [value / total * width * height for value in values]
    rectangles: list[tuple[float, float, float, float]] = []

    def worst(row: list[float], length: float) -> float:
        if not row or length <= 0:
            return float("inf")
        covered = sum(row)
        if covered <= 0:
            return float("inf")
        return max((length * length * max(row)) / (covered * covered), (covered * covered) / (length * length * min(row)))

    def layout_row(row, left, top, box_width, box_height):
        covered = sum(row)
        placed = []
        if box_width >= box_height:
            row_width = covered / box_height if box_height else 0
            cursor = top
            for size in row:
                row_height = size / row_width if row_width else 0
                placed.append((left, cursor, row_width, row_height))
                cursor += row_height
            return placed, left + row_width, top, box_width - row_width, box_height
        row_height = covered / box_width if box_width else 0
        cursor = left
        for size in row:
            row_width = size / row_height if row_height else 0
            placed.append((cursor, top, row_width, row_height))
            cursor += row_width
        return placed, left, top + row_height, box_width, box_height - row_height

    def place(remaining, left, top, box_width, box_height):
        if not remaining:
            return
        if len(remaining) == 1:
            rectangles.append((left, top, box_width, box_height))
            return
        length = box_height if box_width >= box_height else box_width
        row = [remaining[0]]
        index = 1
        while index < len(remaining) and worst(row, length) >= worst(row + [remaining[index]], length):
            row.append(remaining[index])
            index += 1
        placed, left, top, box_width, box_height = layout_row(row, left, top, box_width, box_height)
        rectangles.extend(placed)
        place(remaining[index:], left, top, box_width, box_height)

    place(sizes, x, y, width, height)
    return rectangles


def stacked_mix(annual: pd.DataFrame, mode: str):
    if annual.empty:
        return None
    areas = []
    for name in SOURCE_NAMES:
        data = annual[["year", name]].rename(columns={name: "terawatt_hours"})
        areas.append(
            hv.Area(data, "year", "terawatt_hours", label=name).opts(
                color=SOURCE_COLORS[name],
                line_width=0,
                alpha=0.96,
            )
        )
    stacked = hv.Area.stack(hv.Overlay(areas))
    ylabel = "Share of primary energy (%)" if mode == "share" else "Primary energy (TWh)"
    if mode == "share":
        ylim = (0, 100)
        formatter = NumeralTickFormatter(format="0")
    else:
        peak = float(annual[SOURCE_NAMES].sum(axis=1).max())
        ylim = (0, peak * 1.06 if peak > 0 else 1)
        formatter = NumeralTickFormatter(format="0,0")
    return stacked.opts(
        hv.opts.Area(
            tools=["box_zoom", "reset", "save"],
            default_tools=[],
        ),
        hv.opts.Overlay(
            legend_position="right",
            height=440,
            responsive=True,
            ylabel=ylabel,
            xlabel="Year",
            title="",
            fontsize={"legend": "11px"},
            ylim=ylim,
            yformatter=formatter,
            default_tools=[],
            tools=["box_zoom", "reset", "save"],
            hooks=[stack_hover_hook],
        ),
    )


def source_heatmap(long_frame: pd.DataFrame):
    if long_frame.empty:
        return None
    ordered = long_frame.copy()
    ordered["source"] = pd.Categorical(ordered["source"], SOURCE_NAMES, ordered=True)
    height = max(300, 26 * ordered["group"].nunique() + 90)
    heat = ordered.hvplot.heatmap(
        x="source",
        y="group",
        C="share",
        cmap=["#f6f1e8", "#d5e4de", "#8fbfb4", "#3d9086", "#145e58", "#0c3330"],
        clim=(0, 100),
        colorbar=True,
        height=height,
        responsive=True,
        xlabel="",
        ylabel="",
        title="",
        hover_cols=["share"],
    )
    return heat.opts(
        hover_tooltips=[
            ("Group", "@group"),
            ("Source", "@source"),
            ("Share of primary energy", "@share{0.0}%"),
        ],
        xrotation=40,
        hooks=[style_hook],
        toolbar="above",
        default_tools=[],
        tools=["hover", "reset", "save"],
        fontsize={"xticks": "10px", "yticks": "11px", "cticks": "10px"},
        colorbar_opts={"title": "%", "background_fill_alpha": 0},
    )


def consumption_treemap(frame: pd.DataFrame):
    """Who consumes the energy. Area is primary energy, color is region."""
    data = frame.dropna(subset=["primary_energy_consumption"]).copy()
    data = data[data["primary_energy_consumption"] > 0].sort_values("primary_energy_consumption", ascending=False)
    if data.empty:
        return None
    if len(data) > 16:
        head = data.head(15).copy()
        other_twh = float(data.iloc[15:]["primary_energy_consumption"].sum())
        other = pd.DataFrame(
            [{"country": "All other in filter", "region": "Other", "primary_energy_consumption": other_twh}]
        )
        data = pd.concat([head, other], ignore_index=True)
    rectangles = squarify(data["primary_energy_consumption"].tolist(), 0, 0, 100, 62)
    records = []
    labels = []
    total = float(data["primary_energy_consumption"].sum())
    colors = {**REGION_COLORS, "Other": "#b7ad9f"}
    for row, (left, top, width, height) in zip(data.itertuples(index=False), rectangles):
        if width <= 0 or height <= 0:
            continue
        # Flip so the largest blocks sit at the top of the chart.
        y0 = 62 - (top + height)
        y1 = 62 - top
        records.append(
            {
                "x0": left,
                "y0": y0,
                "x1": left + width,
                "y1": y1,
                "country": row.country,
                "region": row.region,
                "twh": round(float(row.primary_energy_consumption), 1),
                "share": round(100 * float(row.primary_energy_consumption) / total, 1),
            }
        )
        if width > 12 and height > 8:
            labels.append((left + width / 2, (y0 + y1) / 2, row.country))
    tiles = []
    frame = pd.DataFrame(records)
    for region, part in frame.groupby("region"):
        tiles.append(
            hv.Rectangles(part, kdims=["x0", "y0", "x1", "y1"], vdims=["country", "region", "twh", "share"]).opts(
                color=colors.get(region, "#b7ad9f"),
                line_color="#fbf8f3",
                line_width=2,
                tools=["hover"],
                hover_tooltips=[
                    ("Country", "@country"),
                    ("Region", "@region"),
                    ("Primary energy", "@twh{0,0.0} TWh"),
                    ("Share of this chart", "@share{0.0}%"),
                ],
            )
        )
    overlay = hv.Overlay(tiles).opts(
        xaxis=None,
        yaxis=None,
        hooks=[style_hook],
        height=420,
        responsive=True,
        show_legend=False,
        title="",
    )
    if not labels:
        return overlay
    label_frame = pd.DataFrame(labels, columns=["x", "y", "country"])
    text = hv.Labels(label_frame, ["x", "y"], "country").opts(
        text_font_size="10px",
        text_color="#1c1916",
    )
    return (overlay * text).opts(
        hv.opts.Overlay(
            hooks=[style_hook],
            height=420,
            responsive=True,
            show_legend=False,
            xaxis=None,
            yaxis=None,
            xlabel="",
            ylabel="",
        )
    )


WORLD_X = (-168.0, 190.0)
WORLD_Y = (-56.0, 84.0)


def longitude_span(longitudes: list[float]) -> tuple[float, float]:
    """Width of the land, measured across the smaller way around the globe.

    A Fiji ring stored as both 180 and -180 would otherwise look 360 degrees wide.
    """
    points = sorted({float(value) for value in longitudes})
    if not points:
        return WORLD_X
    if len(points) == 1:
        return (points[0] - 9.0, points[0] + 9.0)
    gaps = [(points[index + 1] - points[index], points[index], points[index + 1]) for index in range(len(points) - 1)]
    gaps.append((points[0] + 360.0 - points[-1], points[-1], points[0] + 360.0))
    _width, gap_start, gap_end = max(gaps, key=lambda item: item[0])
    start = gap_end
    end = gap_start if gap_start >= start else gap_start + 360.0
    if start >= 180:
        start -= 360.0
        end -= 360.0
    return (start, end)


def map_limits(records_by_role: dict[str, list]) -> tuple[tuple[float, float], tuple[float, float]]:
    """Frame the countries inside the filter. Countries drawn in gray stay outside the frame."""
    xs: list[float] = []
    ys: list[float] = []
    for role in ("valued", "missing"):
        for record in records_by_role.get(role) or []:
            xs.extend(float(value) for value in record["x"])
            ys.extend(float(value) for value in record["y"])
    if len(xs) < 2 or len(ys) < 2:
        return WORLD_X, WORLD_Y
    x0, x1 = longitude_span(xs)
    if x1 - x0 > 300:
        x_limits = WORLD_X
    else:
        span = max(x1 - x0, 16.0)
        middle = (x0 + x1) / 2
        pad = max(span * 0.08, 1.5)
        x_limits = (middle - span / 2 - pad, middle + span / 2 + pad)
    y0, y1 = min(ys), max(ys)
    span = max(y1 - y0, 10.0)
    middle = (y0 + y1) / 2
    pad = max(span * 0.1, 1.2)
    y_limits = (middle - span / 2 - pad, middle + span / 2 + pad)
    if y_limits[1] - y_limits[0] > 130:
        return WORLD_X, WORLD_Y
    return x_limits, y_limits


def log_window(values, floor: float, ceiling: float) -> tuple[float, float]:
    finite = [float(value) for value in values if value is not None and float(value) > 0]
    if not finite:
        return (floor, ceiling)
    low = max(min(finite) / 1.8, floor)
    high = min(max(finite) * 1.8, ceiling)
    if high <= low * 1.3:
        high = min(low * 4, ceiling)
    return (low, high)


def linear_window(low: float, high: float, floor: float, ceiling: float, minimum: float) -> tuple[float, float]:
    if high < low:
        return (floor, ceiling)
    span = max(high - low, minimum)
    middle = (low + high) / 2
    pad = span * 0.12
    return (max(floor, middle - span / 2 - pad), min(ceiling, middle + span / 2 + pad))


def world_map(records_by_role: dict[str, list], spec: dict, lookup: dict[str, list[str]]):
    """Three polygon layers: outside the filter, in the filter without a value, and colored values."""
    layers = []
    streams = {}
    styles = {
        "outside": ("#e7e1d6", "Outside the current filter"),
        "missing": ("#cfc6b8", "No published value this year"),
    }
    for role, fill in styles.items():
        records = records_by_role.get(role) or []
        if not records:
            continue
        layer = hv.Polygons(records, vdims=["country", "region", "iso", "note"]).opts(
            color=fill[0],
            line_color="#fbf8f3",
            line_width=0.45,
            tools=["hover", "tap"],
            hover_tooltips=[("Country", "@country"), ("", "@note")],
            xaxis=None,
            yaxis=None,
        )
        layers.append(layer)
        streams[role] = (hv.streams.Selection1D(source=layer), lookup[role])
    valued = records_by_role.get("valued") or []
    if valued:
        layer = hv.Polygons(valued, vdims=["country", "region", "iso", "value"]).opts(
            color="value",
            cmap=spec["cmap"],
            clim=spec["clim"],
            colorbar=True,
            clipping_colors={"min": spec["cmap"][0], "max": spec["cmap"][-1]},
            line_color="#f7f3ec",
            line_width=0.5,
            tools=["hover", "pan", "tap", "reset"],
            hover_tooltips=[
                ("Country", "@country"),
                ("Region", "@region"),
                (spec["unit"], "@value{0,0.0}"),
            ],
            colorbar_opts={"title": spec["unit"], "background_fill_alpha": 0},
            xaxis=None,
            yaxis=None,
        )
        layers.append(layer)
        streams["valued"] = (hv.streams.Selection1D(source=layer), lookup["valued"])
    if not layers:
        return None, {}
    x_limits, y_limits = map_limits(records_by_role)
    overlay = hv.Overlay(layers).opts(
        hooks=[map_hook],
        height=520,
        responsive=True,
        xlim=x_limits,
        ylim=y_limits,
        title="",
        bgcolor="#fbf8f3",
    )
    return overlay, streams


def _category_name(value) -> str:
    if isinstance(value, (tuple, list)) and value:
        return str(value[0])
    return str(value)


def violin_hover_hook(plot, element):
    """The violin marks only store geometry.

    The default hover still asks for the original region and value columns,
    which are not on those marks, so Bokeh prints question marks. The box,
    the median dot, and the density shape each get the region's summary.
    """
    style_hook(plot, element)
    from bokeh.models import HoverTool

    figure = plot.state
    figure.tools = [tool for tool in figure.tools if not isinstance(tool, HoverTool)]
    by_glyph = {renderer.glyph.__class__.__name__: renderer for renderer in figure.renderers}
    box = by_glyph.get("VBar")
    median = by_glyph.get("Scatter")
    whisker = by_glyph.get("Segment")
    if box is None or median is None or whisker is None:
        return
    regions = [_category_name(value) for value in box.data_source.data["x"]]
    summary = {
        "region": regions,
        "median": [float(value) for value in median.data_source.data["y"]],
        "lower_quartile": [float(value) for value in box.data_source.data["bottom"]],
        "upper_quartile": [float(value) for value in box.data_source.data["top"]],
        "lowest": [float(value) for value in whisker.data_source.data["y0"]],
        "highest": [float(value) for value in whisker.data_source.data["y1"]],
        "countries": [int(plot.extra_counts.get(region, 0)) for region in regions],
    }
    targets = [box, median, whisker]
    for name in ("Patches", "MultiLine"):
        renderer = by_glyph.get(name)
        if renderer is not None and len(renderer.data_source.data.get("xs", [])) == len(regions):
            targets.append(renderer)
    for renderer in targets:
        payload = dict(renderer.data_source.data)
        payload.update(summary)
        renderer.data_source.data = payload
    figure.add_tools(
        HoverTool(
            renderers=targets,
            tooltips=[
                ("Region", "@region"),
                ("Countries", "@countries"),
                ("Median", "@median{0,0.0}"),
                ("Lower quartile", "@lower_quartile{0,0.0}"),
                ("Upper quartile", "@upper_quartile{0,0.0}"),
                ("Lowest", "@lowest{0,0.0}"),
                ("Highest", "@highest{0,0.0}"),
            ],
        )
    )


def violin_by_region(frame: pd.DataFrame, column: str, unit: str):
    data = frame.dropna(subset=[column, "region"]).copy()
    counts = data.groupby("region")[column].size()
    keep = [region for region in REGIONS if counts.get(region, 0) >= 3]
    data = data[data["region"].isin(keep)]
    if data.empty:
        return None
    data["region"] = pd.Categorical(data["region"], keep, ordered=True)
    plot = data.hvplot.violin(
        y=column,
        by="region",
        color="region",
        cmap=REGION_COLORS,
        legend=False,
        height=380,
        responsive=True,
        xlabel="",
        ylabel=unit,
        title="",
    )
    sized = {region: int(counts.get(region, 0)) for region in keep}

    def hook(plot, element):
        plot.extra_counts = sized
        violin_hover_hook(plot, element)

    return plot.opts(
        hooks=[hook],
        violin_fill_alpha=0.78,
        default_tools=[],
        tools=["hover", "reset", "save"],
    )


def _income_frame_hook(plot, element):
    style_hook(plot, element)
    figure = plot.state
    figure.x_range.bounds = (400, 200_000)
    figure.y_range.bounds = (200, 250_000)


def income_points(frame: pd.DataFrame):
    data = frame.dropna(subset=["gdp_per_capita", "energy_per_capita", "population"]).copy()
    data = data[(data["gdp_per_capita"] > 0) & (data["energy_per_capita"] > 0) & (data["population"] > 0)]
    if len(data) < 3:
        return None, None, None
    root = np.sqrt(data["population"])
    low, high = root.quantile(0.05), root.quantile(0.95)
    span = high - low if high > low else 1
    data["bubble"] = 7 + ((root - low) / span).clip(0, 1.5) * 20
    points = hv.Points(
        data,
        kdims=["gdp_per_capita", "energy_per_capita"],
        vdims=["country", "region", "bubble", "carbon_intensity_elec", "renewables_share_elec", "income_band", "population"],
    ).opts(
        logx=True,
        logy=True,
        color="region",
        cmap=REGION_COLORS,
        size="bubble",
        alpha=0.86,
        line_color="white",
        line_width=0.7,
        tools=["hover", "box_select", "pan", "reset", "save"],
        default_tools=[],
        active_tools=["box_select"],
        hover_tooltips=[
            ("Country", "@country"),
            ("Region", "@region"),
            ("Income band", "@income_band"),
            ("GDP per person", "@gdp_per_capita{0,0}"),
            ("Energy per person", "@energy_per_capita{0,0} kWh"),
            ("Renewable electricity", "@renewables_share_elec{0.0}%"),
            ("Carbon intensity", "@carbon_intensity_elec{0,0} g"),
        ],
        legend_position="top_right",
        height=480,
        responsive=True,
        xlabel="GDP per person, 2011 international $ (log scale)",
        ylabel="Primary energy per person, kWh (log scale)",
        hooks=[_income_frame_hook],
        title="",
        xlim=log_window(data["gdp_per_capita"], 400, 200_000),
        ylim=log_window(data["energy_per_capita"], 200, 250_000),
    )
    linker = hv.link_selections.instance(unselected_alpha=0.15, selection_mode="overwrite")
    linked = linker(points)
    pipe = linker.selection_param(data)
    return linked, pipe, data, linker


def carbon_histogram(frame: pd.DataFrame):
    data = frame.dropna(subset=["carbon_intensity_elec"]) if frame is not None else pd.DataFrame()
    if data.empty:
        return None
    points = hv.Points(data, ["carbon_intensity_elec", "energy_per_capita"])
    histogram = hv.operation.histogram(points, dimension="carbon_intensity_elec", bins=18)
    def histogram_hover_hook(plot, element):
        style_hook(plot, element)
        from bokeh.models import HoverTool

        figure = plot.state
        figure.tools = [tool for tool in figure.tools if not isinstance(tool, HoverTool)]
        quads = [renderer for renderer in figure.renderers if renderer.glyph.__class__.__name__ == "Quad"]
        if not quads:
            return
        columns = quads[0].data_source.data
        count_column = next(name for name in columns if str(name).endswith("_count"))
        figure.add_tools(
            HoverTool(
                renderers=quads,
                tooltips=[
                    ("From", "@left{0,0}"),
                    ("To", "@right{0,0}"),
                    ("Countries", f"@{{{count_column}}}{{0}}"),
                ],
            )
        )

    return histogram.opts(
        color="#0f6e6b",
        alpha=0.9,
        xlabel="Carbon intensity of electricity (gCO₂e/kWh)",
        ylabel="Countries",
        hooks=[histogram_hover_hook],
        height=480,
        responsive=True,
        tools=["hover", "reset", "save"],
        default_tools=[],
        title="",
    )


# The country bars are 480px tall. The top and bottom borders below are the
# ones the hook applies, so eight pixels is a fixed share of that inner axis.
_BAR_HEIGHT = 480
_BAR_BORDER_TOP = 8
_BAR_BORDER_BOTTOM = 96
_BAR_HEADROOM = 1.08
_MIN_SEGMENT_PIXELS = 8


def _format_terawatt_hours(amount: float) -> str:
    """The real amount, with enough decimals that a small positive value stays visible."""
    magnitude = abs(amount)
    if magnitude >= 1:
        return f"{amount:,.1f}"
    if magnitude >= 0.001:
        return f"{amount:.3f}".rstrip("0").rstrip(".")
    text = f"{amount:.4f}".rstrip("0").rstrip(".")
    return text or f"{amount:.2e}"


def _visible_segment_floor(amounts_by_source: dict[str, list[float]]) -> tuple[float, float]:
    """Data-unit thickness that draws as about eight pixels on the linear axis.

    The thickness depends on the axis end, and the axis end depends on how
    much the thin segments were thickened, so the two settle together.
    Returns that thickness and the tallest thickened stack.
    """
    inner = _BAR_HEIGHT - _BAR_BORDER_TOP - _BAR_BORDER_BOTTOM
    share = _MIN_SEGMENT_PIXELS / inner * _BAR_HEADROOM
    widest = max(len(amounts) for amounts in amounts_by_source.values())
    if widest * share >= 0.85:
        share = 0.85 / widest
    true_peak = max(sum(amounts) for amounts in amounts_by_source.values())
    floor = share * true_peak
    for _ in range(24):
        visual_peak = max(
            sum(amount if amount >= floor else floor for amount in amounts)
            for amounts in amounts_by_source.values()
        )
        updated = share * visual_peak
        if abs(updated - floor) <= max(1e-9, abs(updated) * 1e-7):
            floor = updated
            break
        floor = updated
    visual_peak = max(
        sum(amount if amount >= floor else floor for amount in amounts)
        for amounts in amounts_by_source.values()
    )
    return floor, visual_peak


def stacked_share_bars(wide: pd.DataFrame):
    """One vertical bar per source, divided into the countries on the page.

    A segment is that country's consumption of the source, in terawatt-hours.
    A share of one country's own mix is not stacked with another country's share.
    A positive amount that would be thinner than about eight pixels is drawn
    at that thickness. The hover still reads the real terawatt-hours.
    """
    if wide is None or wide.empty or "country" not in getattr(wide, "columns", []):
        return None
    countries = [str(name) for name in dict.fromkeys(wide["country"].astype(str))]
    indexed = wide.assign(country=wide["country"].astype(str)).set_index("country")
    rows = []
    for country in countries:
        record = indexed.loc[country]
        if isinstance(record, pd.DataFrame):
            record = record.iloc[0]
        for source in SOURCE_NAMES:
            if source not in record.index:
                continue
            value = record[source]
            if pd.isna(value):
                continue
            amount = float(value)
            if amount <= 0:
                continue
            rows.append({"source": source, "country": country, "terawatt_hours": amount})
    if not rows:
        return None
    frame = pd.DataFrame(rows)
    groups = {
        source: [float(value) for value in values]
        for source, values in frame.groupby("source")["terawatt_hours"]
    }
    floor, visual_peak = _visible_segment_floor(groups)
    frame["drawn"] = np.maximum(frame["terawatt_hours"].to_numpy(), floor)
    frame["reading"] = [_format_terawatt_hours(value) for value in frame["terawatt_hours"]]
    colors = {
        country: COUNTRY_PALETTE[index % len(COUNTRY_PALETTE)]
        for index, country in enumerate(countries)
    }
    axis_end = visual_peak * _BAR_HEADROOM if visual_peak > 0 else 1

    def stacked_bar_hook(plot, element):
        quiet_hook(plot, element)
        figure = plot.state
        figure.min_border_top = _BAR_BORDER_TOP
        figure.min_border_left = 72
        figure.min_border_bottom = _BAR_BORDER_BOTTOM
        figure.y_range.start = 0
        figure.y_range.end = axis_end
        figure.y_range.reset_start = 0
        figure.y_range.reset_end = axis_end
        x_axis = figure.xaxis[0] if isinstance(figure.xaxis, list) else figure.xaxis
        y_axis = figure.yaxis[0] if isinstance(figure.yaxis, list) else figure.yaxis
        x_axis.major_label_orientation = 0.65
        x_axis.axis_label = ""
        y_axis.axis_label = "Terawatt-hours"
        y_axis.formatter = NumeralTickFormatter(format="0,0")

    return hv.Bars(
        frame,
        [
            hv.Dimension("source", values=list(SOURCE_NAMES)),
            hv.Dimension("country", values=countries),
        ],
        ["drawn", "terawatt_hours", "reading"],
    ).opts(
        stacked=True,
        cmap=colors,
        line_color=None,
        legend_position="right",
        show_legend=True,
        height=_BAR_HEIGHT,
        responsive=True,
        xlabel="",
        ylabel="Terawatt-hours",
        title="",
        ylim=(0, axis_end),
        bar_width=0.72,
        default_tools=[],
        tools=["hover", "reset", "save"],
        hooks=[stacked_bar_hook],
        hover_tooltips=[
            ("Source", "@source"),
            ("Country", "@country"),
            ("Terawatt-hours", "@reading TWh"),
        ],
    )


def parallel_shares(wide: pd.DataFrame):
    if wide.empty:
        return None
    curves = []
    for index, (_, row) in enumerate(wide.iterrows()):
        data = pd.DataFrame(
            {
                "axis": list(range(len(SOURCE_NAMES))),
                "share": [row[name] for name in SOURCE_NAMES],
                "country": row["country"],
                "source": SOURCE_NAMES,
            }
        )
        color = COUNTRY_PALETTE[index % len(COUNTRY_PALETTE)]
        curves.append(
            hv.Curve(data, "axis", ["share", "country", "source"], label=row.country).opts(
                color=color,
                line_width=2.4,
                default_tools=[],
                tools=["hover"],
                hover_tooltips=[
                    ("Country", "@country"),
                    ("Source", "@source"),
                    ("Share", "@share{0.0}%"),
                ],
            )
        )
    return hv.Overlay(curves).opts(
        legend_position="right",
        height=440,
        responsive=True,
        ylabel="Share of primary energy (%)",
        xlabel="",
        ylim=(0, 100),
        xlim=(-0.2, len(SOURCE_NAMES) - 0.8),
        hooks=[parallel_hook],
        title="",
        show_legend=True,
        default_tools=[],
        tools=["hover", "reset", "save"],
    )


def sankey_mix(row: pd.Series, consumption: dict[str, str]):
    """`consumption` maps a source label to its terawatt-hour column."""
    edges = []
    for label, column in consumption.items():
        amount = float(row[column]) if pd.notna(row[column]) else 0.0
        if amount >= 0.05:
            edges.append({"source": row["country"], "target": label, "value": amount})
    if not edges:
        return None
    frame = pd.DataFrame(edges)
    cmap = {**SOURCE_COLORS, row["country"]: "#1c1916"}
    diagram = hv.Sankey(frame, kdims=["source", "target"], vdims="value")

    def sankey_hover_hook(plot, element):
        """Node inspection is the default, and nodes have no source or value column.

        The hover therefore prints question marks. Each node is labeled with its
        name and the terawatt-hours that pass through it.
        """
        style_hook(plot, element)
        from bokeh.models import HoverTool
        from bokeh.models.graphs import NodesOnly

        figure = plot.state
        figure.tools = [tool for tool in figure.tools if not isinstance(tool, HoverTool)]
        graphs = [renderer for renderer in figure.renderers if renderer.__class__.__name__ == "GraphRenderer"]
        if not graphs:
            return
        graph = graphs[0]
        edges = dict(graph.edge_renderer.data_source.data)
        nodes = dict(graph.node_renderer.data_source.data)
        names = [str(value) for value in nodes["node_color"]]
        amounts = []
        for name in names:
            outgoing = sum(float(value) for source, value in zip(edges["source"], edges["value"]) if str(source) == name)
            incoming = sum(float(value) for target, value in zip(edges["target"], edges["value"]) if str(target) == name)
            amounts.append(outgoing if outgoing else incoming)
        nodes["label"] = names
        nodes["amount"] = amounts
        graph.node_renderer.data_source.data = nodes
        graph.inspection_policy = NodesOnly()
        figure.add_tools(
            HoverTool(
                renderers=[graph],
                tooltips=[("Name", "@label"), ("Terawatt-hours", "@amount{0,0.0}")],
            )
        )

    return diagram.opts(
        edge_color="target",
        node_color="index",
        cmap=cmap,
        label_position="right",
        width=520,
        height=440,
        responsive=False,
        tools=["hover"],
        default_tools=[],
        hooks=[sankey_hover_hook],
        title="",
        edge_line_width=0,
        node_padding=12,
    )


def slope_chart(change: pd.DataFrame, year_start: int, year_end: int):
    if change.empty:
        return None
    layers = []
    for index, row in enumerate(change.itertuples(index=False)):
        data = pd.DataFrame(
            {
                "year": [year_start, year_end],
                "share": [row.start, row.end],
                "country": row.country,
            }
        )
        color = COUNTRY_PALETTE[index % len(COUNTRY_PALETTE)]
        layers.append(
            hv.Curve(data, "year", ["share", "country"], label=row.country).opts(
                color=color,
                line_width=2.4,
                default_tools=[],
                tools=["hover"],
                hover_tooltips=[
                    ("Country", "@country"),
                    ("Year", "@year{0}"),
                    ("Low-carbon share", "@share{0.0}%"),
                ],
            )
        )
        layers.append(
            hv.Scatter(data, "year", ["share", "country"]).opts(
                color=color,
                size=9,
                default_tools=[],
                tools=["hover"],
                hover_tooltips=[
                    ("Country", "@country"),
                    ("Year", "@year{0}"),
                    ("Low-carbon share", "@share{0.0}%"),
                ],
            )
        )
    peak = float(change[["start", "end"]].max().max())
    return hv.Overlay(layers).opts(
        hv.opts.Scatter(show_legend=False, size=9),
        hv.opts.Curve(line_width=2.4),
        hv.opts.Overlay(
            legend_position="right",
            height=420,
            responsive=True,
            ylabel="Low-carbon share of primary energy (%)",
            xlabel="",
            hooks=[quiet_hook],
            title="",
            xticks=[year_start, year_end],
            ylim=(0, max(100.0, peak) * 1.06),
            default_tools=[],
            tools=["hover", "reset", "save"],
        ),
    )


def gap_scatter(background: pd.DataFrame, highlighted: pd.DataFrame):
    data = background.dropna(subset=["renewables_share_energy", "renewables_share_elec"])
    if data.empty:
        return None
    x_limits = linear_window(
        float(data["renewables_share_energy"].min()),
        float(data["renewables_share_energy"].max()),
        -3,
        100,
        30,
    )
    y_limits = linear_window(
        float(data["renewables_share_elec"].min()),
        float(data["renewables_share_elec"].max()),
        -3,
        105,
        30,
    )

    def gap_frame_hook(plot, element):
        style_hook(plot, element)
        figure = plot.state
        figure.x_range.bounds = (-3, 100)
        figure.y_range.bounds = (-3, 105)

    base = data.hvplot.scatter(
        x="renewables_share_energy",
        y="renewables_share_elec",
        hover_cols=["country", "region", "renewables_gap"],
        color="#d2c9bb",
        size=48,
        alpha=0.95,
        hover_tooltips=[
            ("Country", "@country"),
            ("Region", "@region"),
            ("Primary energy", "@renewables_share_energy{0.0}%"),
            ("Electricity", "@renewables_share_elec{0.0}%"),
            ("Electricity minus primary", "@renewables_gap{0.0} points"),
        ],
        tools=["hover", "box_zoom", "reset", "save"],
        xlabel="Renewable share of primary energy (%)",
        ylabel="Renewable share of electricity (%)",
        title="",
        height=440,
        responsive=True,
        xlim=x_limits,
        ylim=y_limits,
    )
    diagonal = hv.Curve([(0, 0), (100, 100)]).opts(color="#8a8175", line_dash="dashed", line_width=1.2)
    layers = base * diagonal
    chosen = highlighted.dropna(subset=["renewables_share_energy", "renewables_share_elec"]) if highlighted is not None else pd.DataFrame()
    if not chosen.empty:
        marks = []
        for index, row in enumerate(chosen.itertuples(index=False)):
            marks.append(
                hv.Scatter(
                    pd.DataFrame(
                        {
                            "renewables_share_energy": [row.renewables_share_energy],
                            "renewables_share_elec": [row.renewables_share_elec],
                            "country": [row.country],
                            "region": [getattr(row, "region", "")],
                            "renewables_gap": [getattr(row, "renewables_gap", float("nan"))],
                        }
                    ),
                    "renewables_share_energy",
                    ["renewables_share_elec", "country", "region", "renewables_gap"],
                    label=row.country,
                ).opts(
                    color=COUNTRY_PALETTE[index % len(COUNTRY_PALETTE)],
                    size=10,
                    tools=["hover"],
                    hover_tooltips=[
                        ("Country", "@country"),
                        ("Region", "@region"),
                        ("Primary energy", "@renewables_share_energy{0.0}%"),
                        ("Electricity", "@renewables_share_elec{0.0}%"),
                        ("Electricity minus primary", "@renewables_gap{0.0} points"),
                    ],
                )
            )
        layers = layers * hv.Overlay(marks)
    return layers.opts(
        hv.opts.Overlay(
            hooks=[gap_frame_hook],
            legend_position="right",
            height=440,
            responsive=True,
            title="",
            xlim=x_limits,
            ylim=y_limits,
            default_tools=[],
            tools=["hover", "box_zoom", "reset", "save"],
        ),
        hv.opts.Scatter(tools=["hover"], default_tools=[]),
    )
