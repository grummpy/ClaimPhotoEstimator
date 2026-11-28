"""HTTP API + UI for Claim Photo Estimator."""
from __future__ import annotations

import base64
from pathlib import Path

from . import __version__, claims, vision
from .estimate import load_catalog
from .photos import thumbnail_jpeg
from .report import render
from .webcore import App, Response

STATIC = Path(__file__).parent / "static"


def build_app() -> App:
    app = App(STATIC)

    @app.route("GET", "/api/health")
    def health(query, body):
        return {"ok": True, "app": "Claim Photo Estimator", "version": __version__, "vision": vision.available()}

    @app.route("GET", "/api/catalog")
    def catalog(query, body):
        c = load_catalog()
        return {"label": c["_label"], "items": c["items"]}

    @app.route("GET", "/api/claims")
    def list_(query, body):
        return {"claims": claims.list_claims()}

    @app.route("POST", "/api/claims")
    def create(query, body):
        return claims.create(body.get("title", ""), body.get("kind", "property"))

    @app.route("GET", "/api/claim")
    def get(query, body):
        return claims.load(query.get("id", ""))

    @app.route("POST", "/api/claim/photo")
    def photo(query, body):
        return claims.add_photo(body["id"], body["name"], base64.b64decode(body["b64"]))

    @app.route("GET", "/api/photo")
    def photo_get(query, body):
        return Response(thumbnail_jpeg(claims.photo_bytes(query["id"], query["name"]), int(query.get("size", 360))), 200,
                        "image/jpeg")

    @app.route("POST", "/api/claim/tags")
    def tags(query, body):
        return claims.set_tags(body["id"], body.get("tags") or [])

    @app.route("POST", "/api/claim/estimate")
    def estimate(query, body):
        return claims.run_estimate(body["id"], body.get("settings"))

    @app.route("POST", "/api/claim/suggest")
    def suggest(query, body):
        return {"suggestions": vision.suggest(thumbnail_jpeg(claims.photo_bytes(body["id"], body["photo"]), 1024),
                                              load_catalog())}

    @app.route("GET", "/api/claim/report")
    def report(query, body):
        return Response(render(query.get("id", "")), 200, "text/html; charset=utf-8")

    @app.route("POST", "/api/demo")
    def demo(query, body):
        name = body.get("name", "auto-hail")
        if name not in ("auto-hail", "roof-storm"):
            raise ValueError("unknown demo")
        return claims.load_demo(name)

    return app
