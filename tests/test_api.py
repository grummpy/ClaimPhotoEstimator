import base64
import json
import threading
import urllib.request
from pathlib import Path

from claimestimator.server import build_app
from claimestimator.webcore import make_server

PHOTO = Path(__file__).resolve().parents[1] / "samples/real-public-domain-photos/chrysler-cirrus-missing-bumper.jpg"


def _post(port, path, payload):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(payload).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def test_claim_flow_over_http():
    httpd = make_server(build_app(), 0)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        c = _post(port, "/api/claims", {"title": "API test", "kind": "auto"})
        c = _post(port, "/api/claim/photo", {"id": c["id"], "name": PHOTO.name, "b64": base64.b64encode(PHOTO.read_bytes()).decode()})
        assert PHOTO.name in c["photos"]
        _post(port, "/api/claim/tags", {"id": c["id"], "tags": [{"photo": PHOTO.name, "code": "AUTO-BUMPER", "quantity": 1}]})
        c = _post(port, "/api/claim/estimate", {"id": c["id"], "settings": {"deductible": 250}})
        assert c["estimate"]["lines"][0]["code"] == "AUTO-BUMPER"
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/claim/report?id={c['id']}", timeout=30) as r:
            assert b"DRAFT ESTIMATE" in r.read()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/photo?id={c['id']}&name={PHOTO.name}", timeout=30) as r:
            assert r.headers["Content-Type"] == "image/jpeg"
    finally:
        httpd.shutdown()
        httpd.server_close()
