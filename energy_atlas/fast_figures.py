"""Map and violin figures that stay on the page and only change their data.

HoloViews rebuilds a Bokeh model on every filter change. These two figures are
created once. A later year recolors the countries and replaces the violin
shapes, and the browser keeps the same plot.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from bokeh.models import (
    AllLabels,
    ColorBar,
    ColumnDataSource,
    CustomJS,
    FixedTicker,
    HoverTool,
    LinearColorMapper,
    Range1d,
    TapTool,
)
from bokeh.plotting import figure
from scipy.stats import gaussian_kde

from energy_atlas.charts import map_limits
from energy_atlas.constants import REGIONS, REGION_COLORS
from energy_atlas.theme import style_bokeh_figure

OUTSIDE = "#e7e1d6"
MISSING = "#cfc6b8"
OUTSIDE_NOTE = "Outside the current filter"
MISSING_NOTE = "No published value this year"
AXIS_INK = "#5c564e"

# The browser knows the real frame size. One degree of longitude and one
# degree of latitude should take the same number of pixels, so a country is
# not stretched tall. The geographic window stays in `frame`; padding is only
# applied in the browser, and only within the map bounds.
_ASPECT_JS = """
const src = frame;
function limits() {
  const data = src.data;
  return [data.x0[0], data.x1[0], data.y0[0], data.y1[0]];
}
function clampSpan(start, end, bounds) {
  if (!bounds || bounds.length !== 2 || !isFinite(bounds[0]) || !isFinite(bounds[1])) {
    return [start, end];
  }
  const span = end - start;
  const room = bounds[1] - bounds[0];
  if (span >= room) return [bounds[0], bounds[1]];
  if (start < bounds[0]) {
    end += bounds[0] - start;
    start = bounds[0];
  }
  if (end > bounds[1]) {
    start -= end - bounds[1];
    end = bounds[1];
  }
  return [start, end];
}
function fit() {
  const width = plot.inner_width;
  const height = plot.inner_height;
  if (!width || !height) return;
  const [x0, x1, y0, y1] = limits();
  const spanX = x1 - x0;
  const spanY = y1 - y0;
  if (!(spanX > 0) || !(spanY > 0)) return;
  const chromeY = Math.max(plot.height - height, 28);
  let desired = Math.round(width / (spanX / spanY) + chromeY);
  desired = Math.max(280, Math.min(640, desired));
  if (Math.abs(plot.height - desired) > 2) plot.height = desired;
  const frameW = plot.inner_width || width;
  const frameH = plot.inner_height || height;
  if (!frameW || !frameH) return;
  // Padding is recomputed from the geographic window in `frame`, never from
  // the ranges already on the plot, so a second pass cannot grow the pad.
  // A zoom stays put until that window or the frame size actually changes.
  const geo = [x0, x1, y0, y1].join("|");
  const size = frameW + "x" + frameH;
  if (plot._aspectGeo === geo && plot._aspectSize === size) return;
  const screen = frameW / frameH;
  let nx0 = x0, nx1 = x1, ny0 = y0, ny1 = y1;
  if ((nx1 - nx0) / (ny1 - ny0) < screen) {
    const need = (ny1 - ny0) * screen;
    const mid = (nx0 + nx1) / 2;
    [nx0, nx1] = clampSpan(mid - need / 2, mid + need / 2, plot.x_range.bounds);
  } else {
    const need = (nx1 - nx0) / screen;
    const mid = (ny0 + ny1) / 2;
    [ny0, ny1] = clampSpan(mid - need / 2, mid + need / 2, plot.y_range.bounds);
  }
  plot._aspectGeo = geo;
  plot._aspectSize = size;
  const xr = plot.x_range;
  const yr = plot.y_range;
  xr.start = nx0;
  xr.end = nx1;
  xr.reset_start = nx0;
  xr.reset_end = nx1;
  yr.start = ny0;
  yr.end = ny1;
  yr.reset_start = ny0;
  yr.reset_end = ny1;
}
if (plot.tags.indexOf("aspect-fit") < 0) {
  plot.tags.push("aspect-fit");
  window.addEventListener("resize", function () {
    setTimeout(fit, 100);
  });
}
[0, 100, 400, 1000].forEach(function (wait) { setTimeout(fit, wait); });
"""

_VIOLIN_FIELDS = (
    "region",
    "countries",
    "median",
    "lower_quartile",
    "upper_quartile",
    "lowest",
    "highest",
)


def _blend(palette: list[str], clim: tuple[float, float], value: float) -> str:
    low, high = clim
    if high == low:
        index = 0.0
    else:
        index = (float(value) - low) / (high - low)
    index = min(1.0, max(0.0, index)) * (len(palette) - 1)
    left = int(index)
    right = min(left + 1, len(palette) - 1)
    mix = index - left
    start = _rgb(palette[left])
    end = _rgb(palette[right])
    rgb = tuple(int(start[channel] + (end[channel] - start[channel]) * mix) for channel in range(3))
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _rgb(color: str) -> tuple[int, int, int]:
    text = color.lstrip("#")
    return tuple(int(text[index : index + 2], 16) for index in (0, 2, 4))


def _session_document():
    """The Bokeh document for this Panel session, if a browser is attached."""
    try:
        import panel as pn

        document = pn.state.curdoc
    except Exception:
        document = None
    if document is not None:
        return document
    try:
        from bokeh.io import curdoc

        document = curdoc()
    except Exception:
        return None
    if getattr(document, "session_context", None) is None:
        return None
    return document


class LiveMap:
    """One polygon layer for every country. Year changes patch the fill."""

    def __init__(self, rings: dict, meta: pd.DataFrame, on_iso):
        info = meta.set_index("iso_code")
        xs: list[list[float]] = []
        ys: list[list[float]] = []
        isos: list[str] = []
        countries: list[str] = []
        regions: list[str] = []
        for iso, polygon_rings in rings.items():
            if iso not in info.index:
                continue
            row = info.loc[iso]
            for ring in polygon_rings:
                xs.append([float(point[0]) for point in ring])
                ys.append([float(point[1]) for point in ring])
                isos.append(iso)
                countries.append(str(row["country"]))
                regions.append(str(row["region"]))
        self._xs = xs
        self._ys = ys
        self._isos = isos
        self._roles = ["outside"] * len(isos)
        self._on_iso = on_iso
        self._silent = False
        self._frame_key = None
        self._indicator = None
        count = len(isos)
        self.source = ColumnDataSource(
            data=dict(
                xs=xs,
                ys=ys,
                iso=isos,
                country=countries,
                region=regions,
                fill=[OUTSIDE] * count,
                label=[OUTSIDE_NOTE] * count,
            )
        )
        self.figure = figure(
            height=400,
            sizing_mode="stretch_width",
            x_range=Range1d(-168, 190, bounds=(-180, 200)),
            y_range=Range1d(-56, 84, bounds=(-70, 90)),
            tools="",
            toolbar_location="above",
            title="",
            match_aspect=True,
        )
        renderer = self.figure.patches(
            "xs",
            "ys",
            source=self.source,
            fill_color="fill",
            line_color="#f7f3ec",
            line_width=0.5,
            nonselection_fill_alpha=1,
            nonselection_fill_color="fill",
            selection_line_color="#1c1916",
            selection_line_width=1.2,
        )
        self.figure.add_tools(
            HoverTool(
                renderers=[renderer],
                tooltips=[
                    ("Country", "@country"),
                    ("Region", "@region"),
                    ("Value", "@label"),
                ],
            ),
            TapTool(renderers=[renderer]),
        )
        self.mapper = LinearColorMapper(palette=["#f6f1e8", "#4a1c12"], low=0, high=1)
        self.color_bar = ColorBar(
            color_mapper=self.mapper,
            title="",
            background_fill_alpha=0,
            bar_line_color=None,
            major_tick_line_color="#3c362f",
            title_text_font="Outfit, sans-serif",
            title_text_font_size="11px",
            major_label_text_font="Outfit, sans-serif",
            major_label_text_font_size="11px",
        )
        self.figure.add_layout(self.color_bar, "right")
        style_bokeh_figure(self.figure, hide_axes=True)
        self._window = ColumnDataSource(data=dict(x0=[-168.0], x1=[190.0], y0=[-56.0], y1=[84.0]))
        self._window.js_on_change(
            "data",
            CustomJS(args=dict(plot=self.figure, frame=self._window), code=_ASPECT_JS),
        )
        # The callback lives on this source. A source that nothing in the
        # figure references never joins the document, so the browser never
        # receives the callback. The mark is invisible and is not a hit target.
        self._window_anchor = self.figure.scatter(
            x="x0",
            y="y0",
            source=self._window,
            size=0,
            fill_alpha=0,
            line_alpha=0,
            visible=False,
        )
        self.source.selected.on_change("indices", self._selected)

    def limits(self, isos: set[str]):
        wanted = set(isos)
        xs: list[float] = []
        ys: list[float] = []
        for iso, ring_x, ring_y in zip(self._isos, self._xs, self._ys):
            if iso in wanted:
                xs.extend(ring_x)
                ys.extend(ring_y)
        return map_limits({"valued": [{"x": xs, "y": ys}], "missing": []})

    def apply(self, roles: dict[str, str], values: dict[str, float], spec: dict, frame_isos: set[str]):
        fills: list[str] = []
        labels: list[str] = []
        role_per_ring: list[str] = []
        palette = list(spec["cmap"])
        clim = spec["clim"]
        unit = spec["unit"]
        for iso in self._isos:
            role = roles.get(iso, "outside")
            amount = values.get(iso)
            if role == "valued" and amount is not None and np.isfinite(amount):
                fills.append(_blend(palette, clim, amount))
                labels.append(f"{amount:,.1f} {unit}")
                role_per_ring.append("valued")
            elif role == "missing" or (role == "valued" and amount is None):
                fills.append(MISSING)
                labels.append(MISSING_NOTE)
                role_per_ring.append("missing")
            else:
                fills.append(OUTSIDE)
                labels.append(OUTSIDE_NOTE)
                role_per_ring.append("outside")
        self._roles = role_per_ring
        self._silent = True
        try:
            self.source.patch(
                {
                    "fill": [(index, color) for index, color in enumerate(fills)],
                    "label": [(index, text) for index, text in enumerate(labels)],
                }
            )
            if self.source.selected.indices:
                self.source.selected.indices = []
        finally:
            self._silent = False
        frame_key = frozenset(frame_isos)
        if frame_key != self._frame_key:
            (x0, x1), (y0, y1) = self.limits(frame_isos)
            self._set_range(self.figure.x_range, x0, x1)
            self._set_range(self.figure.y_range, y0, y1)
            span_x = max(x1 - x0, 1.0)
            span_y = max(y1 - y0, 1.0)
            # First paint, before the browser measures the frame. The chart
            # column is about 780px inside the color bar, so the height follows
            # that width. The browser callback then matches the real frame.
            # 748px is the map frame beside the color bar at the atlas column
            # width, and 35px is the toolbar. That pairing keeps a degree of
            # longitude the same length as a degree of latitude.
            self.figure.height = int(min(max(748 / (span_x / span_y) + 35, 300), 640))
            self._window.data = dict(x0=[float(x0)], x1=[float(x1)], y0=[float(y0)], y1=[float(y1)])
            # apply() runs before Panel inserts the figure, so this assignment
            # is the source's initial value and the browser callback does not
            # run. A later tick sends it again once the source has a document.
            self._schedule_aspect_kick()
            self._frame_key = frame_key
        if self._indicator != spec["column"]:
            self.mapper.palette = palette
            self.mapper.low = clim[0]
            self.mapper.high = clim[1]
            title = self.color_bar.title
            if hasattr(title, "text"):
                title.text = unit
            else:
                self.color_bar.title = unit
            self._indicator = spec["column"]

    def _set_range(self, span, start: float, end: float):
        span.start = start
        span.end = end
        span.reset_start = start
        span.reset_end = end

    def _schedule_aspect_kick(self) -> None:
        """Reassign the window after the client has already received the figure.

        The first assignment happens before Panel inserts the model, and a
        write during the insert is folded into that first message. The browser
        then never sees a change, so the aspect callback does not run. Wait
        until the source is in the document and the document is not holding
        events, then send the window again on the following tick.
        """
        document = _session_document()
        if document is None:
            return

        def publish() -> None:
            if getattr(self._window, "document", None) is None:
                return
            data = self._window.data
            previous = data["nonce"][0] if "nonce" in data and len(data["nonce"]) else 0
            self._window.data = {
                "x0": [float(data["x0"][0])],
                "x1": [float(data["x1"][0])],
                "y0": [float(data["y0"][0])],
                "y1": [float(data["y1"][0])],
                "nonce": [int(previous) + 1],
            }

        def kick(remaining: int = 8) -> None:
            rooted = getattr(self._window, "document", None) is not None
            held = bool(getattr(getattr(document, "callbacks", None), "hold_value", None))
            if (not rooted or held) and remaining > 0:
                document.add_next_tick_callback(lambda left=remaining - 1: kick(left))
                return
            document.add_next_tick_callback(publish)

        document.add_next_tick_callback(kick)

    def _selected(self, _attr, _old, new):
        if self._silent or not new:
            return
        index = new[-1]
        if index >= len(self._isos):
            return
        role = self._roles[index] if index < len(self._roles) else "outside"
        self._silent = True
        try:
            self.source.selected.indices = []
        finally:
            self._silent = False
        if role == "outside":
            return
        self._on_iso(self._isos[index])


class LiveViolin:
    """A violin per region, drawn from a kernel density rather than hvPlot."""

    def __init__(self):
        self.body = ColumnDataSource(data=_violin_columns())
        self.box = ColumnDataSource(data=_box_columns())
        self.whisker = ColumnDataSource(data=_whisker_columns())
        self.median = ColumnDataSource(data=_median_columns())
        self.figure = figure(
            height=420,
            sizing_mode="stretch_width",
            x_range=Range1d(-0.7, 0.7),
            y_range=Range1d(0, 1),
            tools="",
            toolbar_location="above",
            title="",
        )
        shape = self.figure.patches(
            "xs",
            "ys",
            source=self.body,
            fill_color="fill",
            fill_alpha=0.55,
            line_color="fill",
            line_width=1.2,
        )
        whisker = self.figure.segment(
            "x0",
            "y0",
            "x1",
            "y1",
            source=self.whisker,
            line_color="#1c1916",
            line_width=1.4,
        )
        box = self.figure.vbar(
            x="x",
            width=0.12,
            bottom="bottom",
            top="top",
            source=self.box,
            fill_color="#fbf8f3",
            line_color="#1c1916",
            line_width=1.2,
        )
        dot = self.figure.scatter(
            "x",
            "y",
            source=self.median,
            size=8,
            marker="circle",
            fill_color="#1c1916",
            line_color="#1c1916",
        )
        self.figure.add_tools(
            HoverTool(
                renderers=[shape, whisker, box, dot],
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
        style_bokeh_figure(self.figure)
        self.figure.min_border_left = 78
        self.figure.min_border_bottom = 72
        self.figure.min_border_top = 12
        self.figure.min_border_right = 18
        _show_axes(self.figure)
        x_axis = _axis(self.figure, "xaxis")
        x_axis.major_label_orientation = 0.6
        y_axis = _axis(self.figure, "yaxis")
        y_axis.axis_label_text_font_size = "12px"

    def apply(self, frame: pd.DataFrame, column: str, unit: str):
        data = frame.dropna(subset=[column, "region"])
        counts = data.groupby("region")[column].size()
        keep = [region for region in REGIONS if int(counts.get(region, 0)) >= 3]
        bodies = _violin_columns()
        boxes = _box_columns()
        whiskers = _whisker_columns()
        medians = _median_columns()
        lows: list[float] = []
        highs: list[float] = []
        for index, region in enumerate(keep):
            values = data.loc[data["region"] == region, column].to_numpy(dtype=float)
            summary = _summary(region, values)
            grid, density = _density(values)
            peak = float(np.max(density)) or 1.0
            half = density / peak * 0.36
            bodies["xs"].append(np.concatenate([index - half, (index + half)[::-1]]).tolist())
            bodies["ys"].append(np.concatenate([grid, grid[::-1]]).tolist())
            bodies["fill"].append(REGION_COLORS.get(region, "#b7ad9f"))
            _stamp(bodies, summary)
            boxes["x"].append(index)
            boxes["bottom"].append(summary["lower_quartile"])
            boxes["top"].append(summary["upper_quartile"])
            _stamp(boxes, summary)
            whiskers["x0"].append(index)
            whiskers["x1"].append(index)
            whiskers["y0"].append(summary["lowest"])
            whiskers["y1"].append(summary["highest"])
            _stamp(whiskers, summary)
            medians["x"].append(index)
            medians["y"].append(summary["median"])
            _stamp(medians, summary)
            lows.append(float(np.min(grid)))
            highs.append(float(np.max(grid)))
        self.body.data = bodies
        self.box.data = boxes
        self.whisker.data = whiskers
        self.median.data = medians
        self.figure.yaxis.axis_label = unit
        count = max(len(keep) - 1, 0)
        self._set_span(self.figure.x_range, -0.7, count + 0.7)
        if lows and highs:
            pad = max((max(highs) - min(lows)) * 0.08, 1.0)
            self._set_span(self.figure.y_range, min(lows) - pad, max(highs) + pad)
            self.figure.title.text = ""
        else:
            self.figure.title.text = "Fewer than three countries in each selected region"
        overrides = {index: region for index, region in enumerate(keep)}
        axis = _axis(self.figure, "xaxis")
        axis.ticker = FixedTicker(ticks=list(range(len(keep))))
        axis.major_label_overrides = overrides
        axis.major_label_orientation = 0.6
        _show_axes(self.figure)

    def _set_span(self, span, start: float, end: float):
        span.start = start
        span.end = end
        span.reset_start = start
        span.reset_end = end


def _axis(figure, name: str):
    axis = getattr(figure, name)
    if isinstance(axis, list):
        return axis[0]
    return axis


def _show_axes(figure):
    """Tick marks and both axis lines stay drawn, including every region name."""
    for name in ("xaxis", "yaxis"):
        axis = getattr(figure, name)
        axes = axis if isinstance(axis, list) else [axis]
        for item in axes:
            item.visible = True
            item.axis_line_color = AXIS_INK
            item.major_tick_line_color = AXIS_INK
            item.minor_tick_line_color = None
            item.axis_line_width = 1.25
            item.major_label_text_color = "#1c1916"
            item.axis_label_text_color = "#1c1916"
            item.major_label_policy = AllLabels()


def _summary(region: str, values: np.ndarray) -> dict:
    q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75])
    return {
        "region": region,
        "countries": int(values.size),
        "median": float(median),
        "lower_quartile": float(q1),
        "upper_quartile": float(q3),
        "lowest": float(np.min(values)),
        "highest": float(np.max(values)),
    }


def _stamp(table: dict, summary: dict):
    for field in _VIOLIN_FIELDS:
        table[field].append(summary[field])


def _density(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    low = float(np.min(values))
    high = float(np.max(values))
    if not np.isfinite(low) or high <= low:
        grid = np.array([low - 1.0, low, low + 1.0])
        return grid, np.array([0.0, 1.0, 0.0])
    pad = max((high - low) * 0.08, 1e-6)
    grid = np.linspace(low - pad, high + pad, 48)
    try:
        density = gaussian_kde(values)(grid)
    except (np.linalg.LinAlgError, ValueError):
        density = np.zeros_like(grid)
        density[len(grid) // 2] = 1.0
    return grid, np.asarray(density, dtype=float)


def _violin_columns() -> dict:
    table = {field: [] for field in _VIOLIN_FIELDS}
    table["xs"] = []
    table["ys"] = []
    table["fill"] = []
    return table


def _box_columns() -> dict:
    table = {field: [] for field in _VIOLIN_FIELDS}
    table.update(x=[], bottom=[], top=[])
    return table


def _whisker_columns() -> dict:
    table = {field: [] for field in _VIOLIN_FIELDS}
    table.update(x0=[], x1=[], y0=[], y1=[])
    return table


def _median_columns() -> dict:
    table = {field: [] for field in _VIOLIN_FIELDS}
    table.update(x=[], y=[])
    return table
