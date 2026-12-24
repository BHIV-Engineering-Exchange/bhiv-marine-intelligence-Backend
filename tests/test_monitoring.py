import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


class MonitoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory()
        self.app = create_app(
            Path(self.temp_directory.name) / "test.db",
            "test-only-signing-key-with-32-bytes-min",
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.temp_directory.cleanup()

    def test_response_has_request_id(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertIn("X-Request-ID", response.headers)

    def test_unhandled_error_is_logged_and_hidden(self) -> None:
        def boom():
            raise RuntimeError("secret internal detail")

        self.app.add_api_route("/boom", boom)
        with self.assertLogs("backend.main", level="ERROR"):
            response = self.client.get("/boom")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["request_id"], response.headers["X-Request-ID"])
        self.assertNotIn("secret internal detail", response.text)
