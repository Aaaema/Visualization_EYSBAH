"""Color, type, and Bokeh styling for the atlas.

Source colors are used only when a mark stands for an energy source.
Region colors are used only when a mark stands for a region.
On maps and heatmaps, color means the magnitude of the chosen indicator.
"""

from __future__ import annotations

PAPER = "#efeae2"
CARD = "#fbf8f3"
INK = "#1c1916"
MUTED = "#6e675e"
LINE = "#e4dcd0"
GRID = "#e6dfd4"
TEAL = "#0f6e6b"

CLEAN_CMAP = ["#f4efe6", "#d5e4de", "#8fbfb4", "#3d9086", "#145e58", "#0c3330"]
BURDEN_CMAP = ["#f6f1e8", "#f0d2c0", "#e09a72", "#c4653a", "#8a341c", "#4a1c12"]
GAP_CMAP = ["#8a341c", "#e0a07a", "#f4efe6", "#7fb3aa", "#0f4f4c"]

CSS = """
@import url("https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,650&family=Outfit:wght@400;500;600&display=swap");

html, body, .bk-root {
  background: #efeae2;
  color: #1c1916;
  font-family: Outfit, "Avenir Next", "Segoe UI", sans-serif;
}

.atlas {
  max-width: 1280px;
  margin: 0 auto;
  padding: 22px 22px 48px;
}

.kicker {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: #0f6e6b;
  font-weight: 600;
}

h1.atlas-title {
  margin: 4px 0 0;
  font-family: Fraunces, Georgia, "Iowan Old Style", serif;
  font-weight: 560;
  font-size: 42px;
  letter-spacing: -0.03em;
  line-height: 1.02;
  color: #1c1916;
}

.deck {
  margin: 8px 0 0;
  max-width: 720px;
  color: #4e483f;
  font-size: 16px;
  line-height: 1.45;
}

.nav-sections .bk-btn-group {
  margin-top: 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 0;
  border: none;
  background: transparent;
}

.nav-sections .bk-btn,
.nav-sections button.bk-btn {
  background: transparent !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  border-radius: 0 !important;
  color: #6e675e !important;
  font-family: Outfit, sans-serif !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  padding: 8px 12px !important;
  box-shadow: none !important;
}

.nav-sections .bk-btn.bk-active,
.nav-sections button.bk-btn.bk-active {
  color: #1c1916 !important;
  border-bottom-color: #0f6e6b !important;
  background: transparent !important;
}

.sidebar {
  background: #fbf8f3;
  border: 1px solid #e4dcd0;
  border-radius: 16px;
  padding: 14px 14px 18px;
  position: sticky;
  top: 12px;
  width: 300px;
  max-width: 100%;
  flex: 0 0 300px;
}

.side-label {
  margin: 16px 0 6px;
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #6e675e;
  font-weight: 600;
}

.side-note, .scope {
  margin: 0 0 8px;
  color: #4e483f;
  font-size: 13px;
  line-height: 1.45;
}

.kpi-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 16px 0;
}

.kpi {
  flex: 1 1 170px;
  background: #fbf8f3;
  border: 1px solid #e4dcd0;
  border-radius: 14px;
  padding: 12px 14px 13px;
}

.kpi-label {
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #6e675e;
  font-weight: 600;
}

.kpi-value {
  margin-top: 4px;
  font-family: Fraunces, Georgia, serif;
  font-size: 28px;
  letter-spacing: -0.03em;
  color: #1c1916;
  line-height: 1.1;
}

.kpi-unit {
  font-family: Outfit, sans-serif;
  font-size: 13px;
  letter-spacing: 0;
  color: #6e675e;
}

.kpi-delta {
  margin-top: 4px;
  font-size: 12px;
  color: #5c564c;
}

.question {
  font-family: Fraunces, Georgia, serif;
  font-size: 26px;
  letter-spacing: -0.02em;
  margin: 0 0 8px;
  line-height: 1.15;
}

.reading, .methods {
  background: #fbf8f3;
  border: 1px solid #e4dcd0;
  border-radius: 14px;
  padding: 14px 16px;
  color: #2a261f;
  font-size: 15px;
  line-height: 1.5;
  margin: 10px 0 14px;
}

.hint {
  margin: 0 0 10px;
  color: #6e675e;
  font-size: 13px;
  line-height: 1.45;
}

.empty {
  background: #fbf8f3;
  border: 1px dashed #d2c8b8;
  border-radius: 14px;
  padding: 28px 18px;
  color: #5c564c;
  font-size: 15px;
  line-height: 1.45;
}

.brief-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.brief-card {
  background: #fbf8f3;
  border: 1px solid #e4dcd0;
  border-radius: 14px;
  padding: 14px 16px 16px;
}

.brief-card h3 {
  margin: 0 0 6px;
  font-family: Fraunces, Georgia, serif;
  font-size: 18px;
  font-weight: 560;
}

.brief-card p {
  margin: 0;
  color: #3c362f;
  font-size: 14px;
  line-height: 1.45;
}

.brief-card .go {
  display: inline-block;
  margin-bottom: 8px;
  color: #0f6e6b;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  font-weight: 600;
}

.footer {
  margin-top: 22px;
  color: #6e675e;
  font-size: 12px;
  line-height: 1.45;
}

.swatches {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin: 4px 0 12px;
}

.swatch {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #3c362f;
}

.swatch i {
  width: 10px;
  height: 10px;
  border-radius: 99px;
  display: inline-block;
}

.methods h2 {
  font-family: Fraunces, Georgia, serif;
  font-size: 22px;
  margin: 18px 0 6px;
}

.methods h2:first-child { margin-top: 0; }

.methods ul { margin: 6px 0 0; padding-left: 18px; }
.methods li { margin: 4px 0; }
.methods code { font-size: 12px; }

.workspace, .split {
  align-items: flex-start;
  gap: 16px;
}

.chart-stage {
  position: relative;
  min-height: 520px;
  flex: 1 1 auto;
}

.chart-stage.pn-loading:after {
  content: "Drawing the charts";
  background-color: rgba(239, 234, 226, 0.84);
  color: #0f6e6b;
  font-family: Outfit, sans-serif;
  font-weight: 600;
  letter-spacing: 0.04em;
  display: flex;
  align-items: center;
  justify-content: center;
  padding-top: 72px;
  box-sizing: border-box;
}

@media (max-width: 900px) {
  h1.atlas-title { font-size: 32px; }
  .brief-grid { grid-template-columns: 1fr; }
  .sidebar {
    position: static;
    width: 100% !important;
    max-width: none;
    flex: 1 1 auto !important;
  }
  .workspace, .split { flex-direction: column !important; }
  .atlas { padding: 16px 12px 36px; }
}
"""


def style_bokeh_figure(figure, *, hide_axes=False):
    """Same paper styling for a Bokeh figure that was not built by HoloViews."""
    style_hook(type("Plot", (), {"state": figure})(), None)
    if not hide_axes:
        return
    if getattr(figure, "grid", None) is not None:
        for grid in _as_list(figure.grid):
            grid.grid_line_color = None
    for axis in _as_list(getattr(figure, "axis", [])):
        axis.visible = False
    figure.outline_line_color = None
    figure.x_range.bounds = (-180, 200)
    figure.y_range.bounds = (-70, 90)
    from bokeh.models import PanTool

    pans = [tool for tool in figure.tools if isinstance(tool, PanTool)]
    if pans:
        figure.toolbar.active_drag = pans[0]


def style_hook(plot, element):
    """Paper background, quiet grid, no library logo."""
    figure = plot.state
    figure.background_fill_color = CARD
    figure.border_fill_color = CARD
    figure.outline_line_color = None
    toolbar = getattr(figure, "toolbar", None)
    if toolbar is not None:
        toolbar.logo = None
        toolbar.autohide = False
    if getattr(figure, "grid", None) is not None:
        for grid in _as_list(figure.grid):
            grid.grid_line_color = GRID
            grid.grid_line_alpha = 0.85
    for axis in _as_list(getattr(figure, "axis", [])):
        axis.axis_line_color = "#d9d0c4"
        axis.major_tick_line_color = "#d9d0c4"
        axis.minor_tick_line_color = None
        axis.axis_label_text_color = "#3c362f"
        axis.major_label_text_color = "#3c362f"
        axis.axis_label_text_font = "Outfit, sans-serif"
        axis.major_label_text_font_size = "11px"
        axis.major_label_text_font_size = "11px"
    if getattr(figure, "title", None) is not None:
        figure.title.text_color = INK
        figure.title.text_font = "Georgia, serif"
        figure.title.text_font_size = "13px"
    for legend in _as_list(getattr(figure, "legend", [])):
        legend.click_policy = "hide"
        legend.label_text_font = "Outfit, sans-serif"
        legend.label_text_font_size = "11px"
        legend.label_text_color = INK
        legend.background_fill_color = CARD
        legend.background_fill_alpha = 0.92
        legend.border_line_color = LINE
        legend.spacing = 2
        legend.padding = 6
    figure.min_border_top = 8
    figure.min_border_right = 12
    _enable_zoom(figure)


def _enable_zoom(figure):
    """Button zoom, box zoom, pan, and reset. The scroll wheel keeps moving the page."""
    from bokeh.models import BoxSelectTool, BoxZoomTool, PanTool, ResetTool, WheelZoomTool, ZoomInTool, ZoomOutTool

    figure.tools = [tool for tool in figure.tools if not isinstance(tool, WheelZoomTool)]
    present = {type(tool) for tool in figure.tools}
    if ZoomInTool not in present:
        figure.add_tools(ZoomInTool(factor=0.25))
    if ZoomOutTool not in present:
        figure.add_tools(ZoomOutTool(factor=0.25, maintain_focus=False))
    if BoxZoomTool not in present:
        figure.add_tools(BoxZoomTool())
    if PanTool not in present:
        figure.add_tools(PanTool())
    if ResetTool not in present:
        figure.add_tools(ResetTool())
    toolbar = figure.toolbar
    toolbar.active_scroll = None
    selects = [tool for tool in figure.tools if isinstance(tool, BoxSelectTool)]
    zooms = [tool for tool in figure.tools if isinstance(tool, BoxZoomTool)]
    if selects:
        toolbar.active_drag = selects[0]
    elif zooms:
        toolbar.active_drag = zooms[0]


def map_hook(plot, element):
    style_hook(plot, element)
    from bokeh.models import PanTool

    figure = plot.state
    figure.grid.grid_line_color = None
    for axis in _as_list(figure.axis):
        axis.visible = False
    figure.outline_line_color = None
    # The opening view is the selected countries. Zoom out can still reach the whole world.
    figure.x_range.bounds = (-180, 200)
    figure.y_range.bounds = (-70, 90)
    pans = [tool for tool in figure.tools if isinstance(tool, PanTool)]
    if pans:
        figure.toolbar.active_drag = pans[0]


def quiet_hook(plot, element):
    """Same paper styling, without a scroll-wheel zoom that steals page scrolling."""
    style_hook(plot, element)
    figure = plot.state
    figure.tools = [tool for tool in figure.tools if tool.__class__.__name__ != "WheelZoomTool"]


def parallel_hook(plot, element):
    style_hook(plot, element)
    from energy_atlas.constants import SOURCE_NAMES

    figure = plot.state
    figure.tools = [tool for tool in figure.tools if tool.__class__.__name__ != "WheelZoomTool"]
    figure.y_range.bounds = (0, 100)
    axis = figure.xaxis[0] if isinstance(figure.xaxis, list) else figure.xaxis
    axis.ticker = list(range(len(SOURCE_NAMES)))
    axis.major_label_overrides = {index: name for index, name in enumerate(SOURCE_NAMES)}
    axis.major_label_orientation = 0.55


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]
