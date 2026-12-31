"""Smoke-test a running packaged AutoBlueprint deployment through HTTP."""

from html.parser import HTMLParser
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree


class FrontendPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root_element = False
        self.modules = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and attrs.get("id") == "root":
            self.root_element = True
        if tag == "script" and attrs.get("type") == "module" and attrs.get("src"):
            self.modules.append(attrs["src"])


def run(base_url):
    base_url = base_url.rstrip("/")

    def request(path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        with urlopen(Request(base_url + path, data=data, headers=headers), timeout=15) as response:
            return response.status, response.headers.get_content_type(), response.read()

    status, mime, body = request("/")
    assert status == 200 and mime == "text/html", (status, mime)
    page = FrontendPage()
    page.feed(body.decode())
    assert page.root_element, "Missing React root"
    assert page.modules, "Missing compiled frontend script"
    for module in page.modules:
        assert module.startswith("/assets/"), f"Unexpected module URL: {module}"
        status, mime, body = request(module)
        assert status == 200 and "javascript" in mime and body, (module, status, mime)
    print("Production HTML and bundled JavaScript: OK")

    status, _, body = request("/healthz")
    assert status == 200 and json.loads(body) == {"status": "ok"}
    print("Health endpoint: OK")
    for origin in ("https://untrusted.example", "http://localhost:5173"):
        with urlopen(Request(base_url + "/healthz", headers={"Origin": origin}), timeout=15) as response:
            assert response.headers.get("Access-Control-Allow-Origin") is None
            assert response.headers.get("Access-Control-Allow-Credentials") is None
        try:
            urlopen(Request(base_url + "/generate", method="OPTIONS", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
            }), timeout=15)
        except HTTPError as error:
            assert error.code in (404, 405), error.code
            assert error.headers.get("Access-Control-Allow-Origin") is None
        else:
            raise AssertionError("Packaged API unexpectedly permits cross-origin preflight")
    print("Cross-origin access not granted in packaged mode: OK")

    payload = {
        "plot": {"width": 15, "length": 20},
        "floors": 1,
        "rooms": {"ground": {"bedrooms": 2, "toilets": 1, "kitchen": True}},
    }
    status, _, body = request("/generate", payload)
    result = json.loads(body)
    assert status == 200 and not result["errors"], result["errors"]
    svg = ElementTree.fromstring(result["svg"])
    assert svg.tag == "{http://www.w3.org/2000/svg}svg"
    assert len(result["geometry"]["rooms"]) >= 6
    assert result["geometry"]["doors"]
    print("Same-origin blueprint generation: OK")

    status, _, body = request("/openapi.json")
    assert status == 200 and "/generate" in json.loads(body)["paths"]
    print("OpenAPI route: OK")

    # Only the compiled frontend is public, never backend source.
    try:
        request("/backend/main.py")
    except HTTPError as error:
        assert error.code == 404, error.code
    else:
        raise AssertionError("Backend source is exposed by the static route")
    print("Backend source not served as a static asset: OK")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/smoke_packaged_app.py http://127.0.0.1:8000")
    run(sys.argv[1])
