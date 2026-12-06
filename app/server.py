"""Local temperature API. Run with python -m app.server."""

import json
import math
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import perf_counter
from urllib.parse import parse_qs

from app.metrics import Metrics

MINIMUM = {"c": -273.15, "f": -459.67, "k": 0.0}
ROUTES = {"/health", "/api/convert", "/metrics"}
METRICS_TYPE = "text/plain; version=0.0.4; charset=utf-8"
JSON_TYPE = "application/json; charset=utf-8"


def convert(query: str) -> dict:
    fields = parse_qs(query, keep_blank_values=True, max_num_fields=8)
    if fields.keys() != {"value", "from", "to"} or any(len(v) != 1 for v in fields.values()):
        raise ValueError("provide value, from and to exactly once")
    source, target = fields["from"][0].lower(), fields["to"][0].lower()
    if source not in MINIMUM or target not in MINIMUM:
        raise ValueError("units must be c, f or k")
    try:
        value = float(fields["value"][0])
    except ValueError as exc:
        raise ValueError("value must be a finite number") from exc
    if not math.isfinite(value):
        raise ValueError("value must be a finite number")
    if value < MINIMUM[source]:
        raise ValueError("temperature is below absolute zero")

    if source == target:
        result = value
    else:
        celsius = {"c": value, "f": (value - 32) / 1.8, "k": value - 273.15}[source]
        result = {"c": celsius, "f": celsius * 1.8 + 32, "k": celsius + 273.15}[target]
    if not math.isfinite(result):
        raise ValueError("result exceeds the numeric range")
    return {"value": value, "from": source, "to": target, "result": round(result, 6)}


class ApiServer(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, address: tuple[str, int], version: str):
        self.app_version = version
        self.metrics = Metrics()
        super().__init__(address, RequestHandler)


class RequestHandler(BaseHTTPRequestHandler):
    server: ApiServer

    def handle_api(self) -> None:
        started = perf_counter()
        path, _, query = self.path.partition("?")
        route = path if path in ROUTES else "unknown"
        status = 200
        content_type = JSON_TYPE
        if self.command != "GET":
            status, data = 405, {"error": "method not allowed"}
        elif path == "/metrics":
            content_type = METRICS_TYPE
            body = self.server.metrics.render()
        elif path == "/health":
            data = {"status": "ok", "version": self.server.app_version}
        elif path == "/api/convert":
            try:
                data = convert(query)
            except ValueError as exc:
                status, data = 400, {"error": str(exc)}
        else:
            status, data = 404, {"error": "route not found"}

        if content_type == JSON_TYPE:
            body = json.dumps(data, allow_nan=False).encode()
        if route != "/metrics":
            self.server.metrics.observe(self.command, route, status, perf_counter() - started)
        self.send_response(status)
        if status == 405:
            self.send_header("Allow", "GET")
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = handle_api


def main() -> None:
    address = os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8000"))
    with ApiServer(address, os.getenv("APP_VERSION", "1.0.0")) as server:
        print(f"Listening on {server.server_address} (version {server.app_version})", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
