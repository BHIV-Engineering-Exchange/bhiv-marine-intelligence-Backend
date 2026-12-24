import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ,
            AUTH_SECRET_KEY="test-only-signing-key-with-32-bytes-min",
            DATABASE_PATH=str(Path(self.temp_directory.name) / "e2e.db"),
        )
        self.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(port)],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                if self.call("/health")[0] == 200:
                    return
            except urllib.error.URLError:
                time.sleep(0.1)
        self.tearDown()
        self.fail("server did not start")

    def tearDown(self) -> None:
        self.server.terminate()
        self.server.wait(timeout=10)
        self.temp_directory.cleanup()

    def call(self, path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode() if body else None
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_viewer_journey(self) -> None:
        user = {"email": "e2e@example.org", "password": "long-enough-test-password"}
        self.assertEqual(self.call("/auth/register", user)[0], 201)
        status, login = self.call("/auth/login", user)
        self.assertEqual(status, 200)
        token = login["access_token"]
        self.assertEqual(self.call("/auth/me", token=token)[0], 200)
        for name in ("ports", "waterways", "coastal_zones", "environmental", "logistics"):
            with self.subTest(dataset=name):
                self.assertEqual(self.call(f"/api/datasets/{name}", token=token)[0], 200)
        self.assertEqual(self.call("/admin/users", token=token)[0], 403)
