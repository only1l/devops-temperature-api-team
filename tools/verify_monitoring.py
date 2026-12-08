"""Verify the provisioned dashboard and query Prometheus directly and through Grafana."""

import argparse
import json
import math
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def get_json(url):
    with urlopen(url, timeout=5) as response:
        return json.load(response)


def values(base, expression):
    query = urlencode({"query": expression})
    response = get_json(f"{base}/api/v1/query?{query}")
    if response["status"] != "success":
        raise ValueError(response)
    return [float(item["value"][1]) for item in response["data"]["result"]]


def inspect(prometheus, grafana):
    dashboard = get_json(f"{grafana}/api/dashboards/uid/temperature-api")["dashboard"]
    queries = {
        f'{panel["title"]} ({target["refId"]})': target["expr"]
        for panel in dashboard["panels"]
        for target in panel.get("targets", [])
        if "expr" in target
    }
    if len(dashboard["panels"]) < 4 or not queries:
        raise ValueError("Expected at least four provisioned dashboard panels")
    up = 'up{job="temperature-api"}'
    total = 'sum(http_requests_total{job="temperature-api"})'
    proxy = f"{grafana}/api/datasources/proxy/uid/prometheus"
    if values(prometheus, up) != [1.0] or values(proxy, up) != [1.0]:
        raise ValueError("The API scrape target is not up")
    count = values(proxy, total)
    if len(count) != 1 or count[0] < 1:
        raise ValueError("Waiting for the first application request to be scraped")
    panel_values = {name: values(proxy, expr) for name, expr in queries.items()}
    if any(not points or not all(map(math.isfinite, points)) for points in panel_values.values()):
        raise ValueError("Waiting for dashboard time series with recent traffic")
    return {
        "dashboard": dashboard["title"],
        "uid": dashboard["uid"],
        "target_up": 1,
        "requests_observed": int(count[0]),
        "panels": {name: {"query": expr, "values": panel_values[name]}
                   for name, expr in queries.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prometheus-port", type=int, default=9090)
    parser.add_argument("--grafana-port", type=int, default=3000)
    args = parser.parse_args()
    deadline = time.monotonic() + 90
    while True:
        try:
            result = inspect(
                f"http://127.0.0.1:{args.prometheus_port}",
                f"http://127.0.0.1:{args.grafana_port}",
            )
            print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
            return
        except (URLError, OSError, ValueError, KeyError) as exc:
            if time.monotonic() >= deadline:
                raise SystemExit(f"Monitoring verification failed: {exc}") from exc
            time.sleep(2)


if __name__ == "__main__":
    main()
