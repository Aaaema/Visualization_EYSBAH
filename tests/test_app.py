"""The published host imports app.py and starts the top-level app."""


def test_app_module_exports_an_asgi_application():
    import app as atlas_app

    assert callable(atlas_app.app)
    # A published session token is sent with the chart connection. It must not
    # carry the hosting platform's request headers.
    assert atlas_app.app._core.include_headers == []
    assert "energy-mix-atlas.apps.grok.bot" in atlas_app.app._core.websocket_origins
