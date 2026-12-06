"""Thread-safe Prometheus text exposition for the service's fixed HTTP routes."""

from collections import Counter
from dataclasses import dataclass, field
from threading import Lock

BOUNDS = (0.0001, 0.00025, 0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.1, 0.5, 1, 5)


@dataclass
class Distribution:
    buckets: list[int] = field(default_factory=lambda: [0] * len(BOUNDS))
    count: int = 0
    total: float = 0.0

    def observe(self, seconds: float) -> None:
        self.count += 1
        self.total += seconds
        for index, bound in enumerate(BOUNDS):
            if seconds <= bound:
                self.buckets[index] += 1


class Metrics:
    def __init__(self) -> None:
        self.lock = Lock()
        self.requests = Counter({
            ("GET", "/health", 200): 0,
            ("GET", "/api/convert", 200): 0,
            ("GET", "/api/convert", 400): 0,
        })
        self.durations = {
            ("GET", "/health"): Distribution(),
            ("GET", "/api/convert"): Distribution(),
        }

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        with self.lock:
            self.requests[method, route, status] += 1
            key = method, route
            if key not in self.durations:
                self.durations[key] = Distribution()
            self.durations[key].observe(seconds)

    def render(self) -> bytes:
        prefix = "http_request_duration_seconds"
        lines = [
            "# HELP http_requests_total HTTP requests handled, excluding metrics scrapes.",
            "# TYPE http_requests_total counter",
        ]
        with self.lock:
            for (method, route, status), count in sorted(self.requests.items()):
                labels = f'method="{method}",route="{route}",status="{status}"'
                lines.append(f"http_requests_total{{{labels}}} {count}")
            lines += [
                f"# HELP {prefix} Application processing time before response transmission.",
                f"# TYPE {prefix} histogram",
            ]
            for (method, route), dist in sorted(self.durations.items()):
                labels = f'method="{method}",route="{route}"'
                for bound, count in zip(BOUNDS, dist.buckets, strict=True):
                    lines.append(f'{prefix}_bucket{{{labels},le="{bound}"}} {count}')
                lines += [
                    f'{prefix}_bucket{{{labels},le="+Inf"}} {dist.count}',
                    f"{prefix}_sum{{{labels}}} {dist.total}",
                    f"{prefix}_count{{{labels}}} {dist.count}",
                ]
        return ("\n".join(lines) + "\n").encode()
