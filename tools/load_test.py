"""Fixed-rate HTTP load against the local temperature API (Python standard library)."""

import argparse
import http.client
import json
import math
import platform
import re
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

CASES = {
    "convert": (
        "/api/convert?value=20&from=c&to=f",
        200,
        {"value": 20, "from": "c", "to": "f", "result": 68},
    ),
    "health": ("/health", 200, {"status": "ok"}),
    "invalid_value": (
        "/api/convert?value=bad&from=c&to=f",
        400,
        {"error": "value must be a finite number"},
    ),
}
MIX = (
    "convert",
    "health",
    "convert",
    "invalid_value",
    "convert",
    "health",
    "convert",
    "convert",
    "health",
    "convert",
)


def get(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read().decode("utf-8")
    finally:
        connection.close()


def measure(port, name):
    path, expected_status, expected_fields = CASES[name]
    started = time.perf_counter()
    status, body, error = 0, None, None
    try:
        status, text = get(port, path)
        body = json.loads(text)
        if status != expected_status or not isinstance(body, dict):
            error = "Unexpected status or JSON type"
        elif any(body.get(key) != value for key, value in expected_fields.items()):
            error = "Unexpected response fields"
    except (OSError, http.client.HTTPException, ValueError) as exc:
        error = str(exc)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return name, status, body, error, elapsed_ms


def http_counters(port):
    status, metrics = get(port, "/metrics")
    if status != 200:
        raise RuntimeError(f"GET /metrics returned HTTP {status}")
    counters = Counter()
    for line in metrics.splitlines():
        if line.startswith("http_requests_total{"):
            labels, value = line.rsplit("}", 1)
            status_label = re.search(r'\bstatus="(\d{3})"', labels)
            if status_label:
                counters[status_label[1]] += int(float(value))
    return counters


def latency(times):
    if not times:
        return {}
    ordered = sorted(times)
    return {
        "mean": round(statistics.mean(ordered), 3),
        "p50": round(ordered[math.ceil(0.50 * len(ordered)) - 1], 3),
        "p95": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 3),
        "p99": round(ordered[math.ceil(0.99 * len(ordered)) - 1], 3),
        "max": round(ordered[-1], 3),
    }


def run(args):
    # Warm-up stays outside the measurement interval.
    warmup = measure(args.port, "health")
    if warmup[3]:
        raise RuntimeError(f"GET /health failed before the test: {warmup[3]}")
    before = http_counters(args.port)
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    results, active = [], []
    skipped = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        start = time.perf_counter()
        for index in range(args.seconds * args.rate):
            time.sleep(max(0.0, start + index / args.rate - time.perf_counter()))
            finished = [item for item in active if item.done()]
            results.extend(item.result() for item in finished)
            active = [item for item in active if item not in finished]
            if len(active) == args.workers:
                skipped += 1
            else:
                active.append(pool.submit(measure, args.port, MIX[index % len(MIX)]))
        results.extend(item.result() for item in active)
        time.sleep(max(0.0, start + args.seconds - time.perf_counter()))
        elapsed = time.perf_counter() - start
    after = http_counters(args.port)
    scenarios = {}
    errors = []
    for name, (path, expected_status, _) in CASES.items():
        rows = [item for item in results if item[0] == name]
        scenarios[name] = {
            "path": path,
            "expected_status": expected_status,
            "requests": len(rows),
            "unexpected": sum(item[3] is not None for item in rows),
            "status_counts": dict(Counter(str(item[1]) for item in rows)),
            "latency_ms": latency([item[4] for item in rows]),
            "example_body": rows[0][2] if rows else None,
        }
        errors.extend(
            {"scenario": name, "status": item[1], "message": item[3]} for item in rows if item[3]
        )
    return {
        "started_at_utc": started_at,
        "client_os": platform.system(),
        "client_python": platform.python_version(),
        "target": f"http://127.0.0.1:{args.port}",
        "service_version": warmup[2].get("version"),
        "duration_target_s": args.seconds,
        "elapsed_s": round(elapsed, 3),
        "target_rps": args.rate,
        "workers": args.workers,
        "scheduled": args.rate * args.seconds,
        "requests": len(results),
        "achieved_rps": round(len(results) / elapsed, 3),
        "skipped_busy": skipped,
        "unexpected": len(errors),
        "error_examples": errors[:5],
        "latency_ms": latency([item[4] for item in results]),
        "scenarios": scenarios,
        "server_http_requests_delta_by_status": {
            status: after[status] - before[status] for status in sorted(before.keys() | after)
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--rate", type=int, default=10, help="Target requests per second")
    parser.add_argument("--workers", type=int, default=4, help="Maximum concurrent connections")
    parser.add_argument("--output", type=Path, help="Also write JSON to this file")
    args = parser.parse_args()
    for name, limit in (("port", 65535), ("seconds", 120), ("rate", 25), ("workers", 8)):
        if not 1 <= getattr(args, name) <= limit:
            parser.error(f"--{name} must be between 1 and {limit}")
    report = run(args)
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return int(bool(report["unexpected"] or report["skipped_busy"]))


if __name__ == "__main__":
    raise SystemExit(main())
