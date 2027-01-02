"""Hosted WSGI adapter keeps the dashboard API reachable behind the publish gate."""

from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from wsgiref.util import setup_testing_defaults

from countercurrent import hosted


def call(path, *, method="GET", token=None, origin=None, payload=None, host="countercurrent.example",
         fetch_site=None):
    environ = {}
    setup_testing_defaults(environ)
    route, _, query = path.partition("?")
    environ["REQUEST_METHOD"] = method
    environ["PATH_INFO"] = route
    environ["QUERY_STRING"] = query
    environ["HTTP_HOST"] = host
    if token is not None:
        environ["HTTP_X_COUNTERCURRENT_TOKEN"] = token
    if origin is not None:
        environ["HTTP_ORIGIN"] = origin
    if fetch_site is not None:
        environ["HTTP_SEC_FETCH_SITE"] = fetch_site
    if payload is not None:
        body = json.dumps(payload).encode()
        environ["CONTENT_TYPE"] = "application/json"
        environ["CONTENT_LENGTH"] = str(len(body))
        environ["wsgi.input"] = BytesIO(body)
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    chunks = hosted.app(environ, start_response)
    body = b"".join(chunks)
    return captured["status"], captured["headers"], body


class HostedDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls._old = {key: os.environ.get(key) for key in
                    ("CURSOR_APP_ID", "COUNTERCURRENT_DATA_DIR", "COUNTERCURRENT_SESSION_SECRET")}
        os.environ["CURSOR_APP_ID"] = "hosted-test-app"
        os.environ["COUNTERCURRENT_DATA_DIR"] = cls.temp.name
        os.environ["COUNTERCURRENT_SESSION_SECRET"] = "hosted-test-secret"
        hosted.reset_application()
        cls.token = hosted.application().token

    @classmethod
    def tearDownClass(cls):
        hosted.reset_application()
        for key, value in cls._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        cls.temp.cleanup()

    def test_dashboard_and_assets_load_for_a_published_host(self):
        status, headers, body = call("/")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn(b"WinCon", body)
        self.assertNotIn(b"Countercurrent", body)
        self.assertNotIn(b"__SESSION_TOKEN__", body)
        self.assertIn(self.token.encode(), body)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for route in ("/app.js", "/app.css"):
            status, _, asset = call(route)
            self.assertTrue(status.startswith("200"), route)
            self.assertTrue(asset)

    def test_api_requires_session_token_and_then_returns_catalog_status(self):
        status, _, body = call("/api/status")
        self.assertTrue(status.startswith("403"), body)
        status, _, body = call("/api/catalog", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        catalog = json.loads(body)
        self.assertGreater(len(catalog["species"]), 0)
        status, _, body = call("/api/showcase", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        status, _, body = call("/api/trade-list", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        trade = json.loads(body)
        status, _, body = call("/api/storage-review", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        self.assertEqual(json.loads(body)["status"], "missing_scans")
        self.assertEqual(trade["status"], "missing_scans")
        status, _, body = call("/api/best-teams?format=master-mega&mode=open", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        self.assertEqual(json.loads(body)["status"], "missing")
        self.assertEqual([row["label"] for row in trade["formats"]],
                         ["GL", "GL Mega", "UL", "UL Mega", "ML", "ML Mega"])
        status, _, body = call("/api/status", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        status, _, body = call("/api/capabilities", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        status, _, body = call("/api/workspace", token=self.token)
        self.assertTrue(status.startswith("200"), body)
        status, _, body = call("/api/jobs", token=self.token)
        self.assertTrue(status.startswith("200"), body)

    def test_published_host_header_is_accepted(self):
        status, _, body = call("/api/status", token=self.token, host="provider.internal")
        self.assertTrue(status.startswith("200"), body)

    def test_cross_origin_browser_request_is_rejected(self):
        status, _, body = call("/api/status", token=self.token, origin="javascript:alert(1)")
        self.assertTrue(status.startswith("403"), body)
        status, _, body = call("/api/status", token=self.token, origin="http://attacker.example")
        self.assertTrue(status.startswith("403"), body)
        status, _, body = call("/api/status", token=self.token, fetch_site="cross-site")
        self.assertTrue(status.startswith("403"), body)

    def test_trait_search_post_works(self):
        status, _, body = call("/api/traits", method="POST", token=self.token, payload={
            "mode": "species", "require_species_traits": [], "max_missing_species_traits": 0, "limit": 1,
        })
        self.assertTrue(status.startswith("200"), body)
        self.assertEqual(json.loads(body)["mode"], "species")

    def test_unknown_job_poll_returns_the_deleted_job_error(self):
        status, _, body = call("/api/jobs/" + ("e" * 24), token=self.token)
        self.assertTrue(status.startswith("400"), body)
        self.assertEqual(json.loads(body)["error"], "Unknown or deleted job")

    def test_session_token_is_stable_for_the_same_published_secret(self):
        first = hosted.session_token()
        second = hosted.session_token()
        self.assertEqual(first, second)
        self.assertEqual(first, self.token)
        self.assertTrue(Path(self.temp.name).exists())

    def test_root_page_loads_without_a_signed_in_viewer(self):
        status, _, body = call("/")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn(b"WinCon", body)
        self.assertNotIn(b"__SESSION_TOKEN__", body)


class HostedStartupIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self._old = {key: os.environ.get(key) for key in
                     ("CURSOR_APP_ID", "COUNTERCURRENT_DATA_DIR", "COUNTERCURRENT_SESSION_SECRET",
                      "DATABASE_URL", "VERCEL")}
        os.environ["CURSOR_APP_ID"] = "hosted-startup-app"
        os.environ["VERCEL"] = "1"
        os.environ["COUNTERCURRENT_DATA_DIR"] = self.temp.name
        os.environ["COUNTERCURRENT_SESSION_SECRET"] = "hosted-startup-secret"
        hosted.reset_application()

    def tearDown(self):
        hosted.reset_application()
        for key, value in self._old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.temp.cleanup()

    def test_root_page_loads_when_published_database_is_unreachable(self):
        os.environ["DATABASE_URL"] = "postgresql://invalid:invalid@127.0.0.1:1/none"
        hosted.reset_application()
        status, _, body = call("/")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn(b"WinCon", body)
        self.assertIn(hosted.session_token().encode(), body)
        status, _, payload = call("/api/status", token=hosted.session_token())
        self.assertTrue(status.startswith("500"), payload)
        self.assertIn(b"Dashboard startup failed", payload)
