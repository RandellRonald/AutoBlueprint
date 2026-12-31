"""Exercise the running FastAPI application over HTTP with no extra test dependencies."""

import copy
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
VALID_REQUEST = {
    "plot": {"width": 15, "length": 20},
    "floors": 1,
    "rooms": {"ground": {"bedrooms": 2, "toilets": 1, "kitchen": True}},
}


class ApiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ask the OS for a free loopback port so parallel local runs do not
        # collide with a developer's existing server on :8000.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.server_log = tempfile.TemporaryFile()
        cls.addClassCleanup(cls.server_log.close)
        server_env = os.environ.copy()
        server_env.pop("AUTOBLUEPRINT_FRONTEND_DIR", None)
        cls.server = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "backend.main:app",
                "--host", "127.0.0.1", "--port", str(port),
            ],
            cwd=ROOT,
            env=server_env,
            stdout=cls.server_log,
            stderr=subprocess.STDOUT,
        )
        cls.addClassCleanup(cls.stop_server)

        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if cls.server.poll() is not None:
                break
            try:
                status, _ = cls.request("/")
                if status == 200:
                    return
            except (URLError, TimeoutError):
                pass
            time.sleep(0.2)
        cls.stop_server()
        cls.server_log.seek(0)
        log = cls.server_log.read().decode(errors="replace")
        raise RuntimeError(f"FastAPI did not become ready:\n{log}")

    @classmethod
    def stop_server(cls):
        if cls.server.poll() is None:
            cls.server.terminate()
            try:
                cls.server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.server.kill()
                cls.server.wait()

    @classmethod
    def request(cls, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        headers = {} if data is None else {"Content-Type": "application/json"}
        request = Request(cls.base_url + path, data=data, headers=headers)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response)

    def test_health(self):
        status, response = self.request("/")
        self.assertEqual(status, 200)
        self.assertEqual(response, {"message": "AutoBlueprint Backend Online"})

    def test_healthz(self):
        status, response = self.request("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(response, {"status": "ok"})

    def test_dev_cors(self):
        for origin, expected_status, expected_origin in (
            ("http://localhost:5173", 200, "http://localhost:5173"),
            ("http://127.0.0.1:5173", 200, "http://127.0.0.1:5173"),
            ("https://untrusted.example", 400, None),
        ):
            request = Request(self.base_url + "/generate", method="OPTIONS", headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            })
            try:
                response = urlopen(request, timeout=5)
            except HTTPError as exc:
                response = exc
            with response:
                self.assertEqual(response.status, expected_status)
                self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), expected_origin)
                self.assertIsNone(response.headers.get("Access-Control-Allow-Credentials"))

    def test_invalid_static_config_fails_at_startup(self):
        # A broken deployment must not report healthy with no frontend build.
        with tempfile.TemporaryDirectory() as missing_frontend:
            env = os.environ.copy()
            env["AUTOBLUEPRINT_FRONTEND_DIR"] = missing_frontend
            result = subprocess.run(
                [sys.executable, "-c", "import backend.main"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must contain a built index.html", result.stderr)

    def test_generate_returns_svg_and_geometry(self):
        status, response = self.request("/generate", VALID_REQUEST)
        self.assertEqual(status, 200)
        self.assertEqual(response["errors"], [])
        root = ElementTree.fromstring(response["svg"])
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        geometry = response["geometry"]
        rooms = geometry["rooms"]
        self.assertGreaterEqual(len(rooms), 6)
        self.assertGreater(len(geometry["walls"]), 0)
        self.assertGreater(len(geometry["doors"]), 0)
        self.assertTrue({"entry", "corridor", "kitchen", "toilet"} <= {room["type"] for room in rooms})

    def test_invalid_room_requirements_return_errors_without_geometry(self):
        invalid = copy.deepcopy(VALID_REQUEST)
        invalid["rooms"]["ground"]["toilets"] = 0
        status, response = self.request("/generate", invalid)
        self.assertEqual(status, 200)
        self.assertTrue(response["errors"])
        self.assertEqual(response["svg"], "")
        self.assertEqual(response["geometry"]["rooms"], [])
        self.assertEqual(response["geometry"]["walls"], [])

    def test_invalid_plot_returns_schema_error(self):
        invalid = copy.deepcopy(VALID_REQUEST)
        invalid["plot"]["width"] = 1
        status, response = self.request("/generate", invalid)
        self.assertEqual(status, 422)
        self.assertTrue(response["detail"])


if __name__ == "__main__":
    unittest.main()
