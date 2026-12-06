import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Thread
from unittest.mock import patch

from app.metrics import Metrics
from app.server import ApiServer, RequestHandler, convert


class ConversionTests(unittest.TestCase):
    def test_reference_temperatures(self):
        for value, source, target, expected in [
            (20, "c", "f", 68),
            (32, "f", "c", 0),
            (273.15, "k", "c", 0),
            (0, "k", "f", -459.67),
            (-459.67, "f", "k", 0),
            (100, "c", "k", 373.15),
            (-40, "c", "c", -40),
        ]:
            with self.subTest(source=source, target=target):
                response = convert(f"value={value}&from={source}&to={target}")
                self.assertAlmostEqual(response["result"], expected)

    def test_rejects_values_below_absolute_zero(self):
        for query in ["from=c&value=-274", "from=f&value=-460", "from=k&value=-0.1"]:
            with self.subTest(query=query), self.assertRaisesRegex(ValueError, "absolute zero"):
                convert(f"to=c&{query}")

    def test_rejects_nonfinite_input(self):
        for value in ["NaN", "inf", "-inf", "1e999", "", "bad"]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "finite number"):
                convert(f"value={value}&from=c&to=f")

    def test_rejects_overflow_in_result(self):
        with self.assertRaisesRegex(ValueError, "numeric range"):
            convert("value=1.5e308&from=c&to=f")

    def test_rejects_missing_duplicate_unknown_parameters_and_units(self):
        for query in [
            "value=1&from=c",
            "value=1&from=c&to=k&value=2",
            "value=1&from=c&to=k&extra=bad",
            "value=1&from=c&to=unknown",
        ]:
            with self.subTest(query=query), self.assertRaises(ValueError):
                convert(query)


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        silence_access_log = patch.object(RequestHandler, "log_message")
        silence_access_log.start()
        cls.addClassCleanup(silence_access_log.stop)
        cls.server = ApiServer(("127.0.0.1", 0), "test-version")
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, method="GET"):
        connection = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def test_health(self):
        status, headers, body = self.request("/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual(json.loads(body), {"status": "ok", "version": "test-version"})

    def test_conversion_over_http(self):
        status, _, body = self.request("/api/convert?value=20&from=c&to=f")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"value": 20, "from": "c", "to": "f", "result": 68})

    def test_bad_conversion_over_http(self):
        status, _, body = self.request("/api/convert?value=bad&from=c&to=f")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "value must be a finite number"})

    def test_unknown_route(self):
        status, _, body = self.request("/missing")
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body), {"error": "route not found"})

    def test_unsupported_method(self):
        status, headers, _ = self.request("/api/convert", method="POST")
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "GET")

    def test_metrics_scrapes_do_not_count_as_api_traffic(self):
        _, _, _ = self.request("/user-generated-path")
        status, headers, body = self.request("/metrics")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_param("version"), "0.0.4")
        self.assertIn(b'# TYPE http_request_duration_seconds histogram\n', body)
        self.assertIn(b'route="unknown",status="404"', body)
        self.assertNotIn(b"user-generated-path", body)
        self.assertNotIn(b'route="/metrics"', body)
        self.assertEqual(self.request("/metrics")[2], body)


class MetricTests(unittest.TestCase):
    def test_concurrent_updates_and_cumulative_buckets(self):
        metrics = Metrics()

        def observe_batch(_):
            for _ in range(100):
                metrics.observe("GET", "/health", 200, 0.002)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(observe_batch, range(8)))
        body = metrics.render().decode()
        labels = 'method="GET",route="/health"'
        self.assertIn(f'http_requests_total{{{labels},status="200"}} 800\n', body)
        self.assertIn(f'http_request_duration_seconds_bucket{{{labels},le="0.001"}} 0\n', body)
        self.assertIn(f'http_request_duration_seconds_bucket{{{labels},le="0.0025"}} 800\n', body)
        self.assertIn(f'http_request_duration_seconds_bucket{{{labels},le="+Inf"}} 800\n', body)
        self.assertIn(f"http_request_duration_seconds_count{{{labels}}} 800\n", body)
