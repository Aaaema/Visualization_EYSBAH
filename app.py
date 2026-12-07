"""Entry point for the Energy Mix Atlas.

Locally:

    panel serve app.py --port 8741 --address 0.0.0.0 --index app.py

Hosts that import this file start the top-level ``app`` ASGI application.
"""

import holoviews as hv
import panel as pn
from panel.io.asgi import build_asgi_app

from energy_atlas.theme import CSS

pn.extension("tabulator", sizing_mode="stretch_width", raw_css=[CSS])
pn.config.throttled = True
pn.config.loading_spinner = "arc"
pn.config.loading_color = "#0f6e6b"
hv.extension("bokeh")

from energy_atlas.dashboard import Atlas  # noqa: E402

_dashboard = Atlas().view.servable(title="Energy Mix Atlas")
# The published host only upgrades a small handshake, and it serves the page
# on a public name that is not the internal host. Keep the session token to
# the session id, and accept the public site as a chart connection.
app = build_asgi_app(
    _dashboard,
    title="Energy Mix Atlas",
    use_xheaders=True,
    include_headers=[],
    include_cookies=[],
    websocket_origin=[
        "energy-mix-atlas.apps.grok.bot",
        "*.apps.grok.bot",
        "*.vercel.app",
    ],
)
