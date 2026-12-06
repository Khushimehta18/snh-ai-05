"""Measure how long one decision takes through a running backend (NFR6, Issue #212).

Usage: API_TOKEN=... python -m scripts.measure_latency http://127.0.0.1:8772 [runs]
Each run submits one synthetic application (S1 to S5 in turn), verifies it and makes a decision. Times are wall clock
on the client, include HTTP and the database, and cover the recorded provider only (no model call is made on this path).
"""
import os
import statistics
import sys
import time

import httpx

from backend.app.evidence import generator as g
from scripts.seed_demo import body


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(p * (len(ordered) - 1)))]


def main(base: str, runs: int) -> int:
    token = os.environ.get("API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    scenarios = g.core_scenarios()
    steps: dict[str, list[float]] = {"submit": [], "verify": [], "decision": [], "total": []}
    with httpx.Client(base_url=base, timeout=30, headers=headers) as c:
        c.get("/health").raise_for_status()
        for i in range(runs):
            app = scenarios[i % len(scenarios)]
            t0 = time.perf_counter()
            app_id = c.post("/applications", json=body(app)).raise_for_status().json()["application_id"]
            t1 = time.perf_counter()
            c.post(f"/applications/{app_id}/verify").raise_for_status()
            t2 = time.perf_counter()
            c.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"}).raise_for_status()
            t3 = time.perf_counter()
            for name, value in zip(steps, (t1 - t0, t2 - t1, t3 - t2, t3 - t0), strict=True):
                steps[name].append(value * 1000)
    print(f"{runs} runs against {base}")
    for name, values in steps.items():
        print(f"{name:9} median {statistics.median(values):7.1f} ms   p95 {percentile(values, 0.95):7.1f} ms   "
              f"max {max(values):7.1f} ms")
    return 0


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8772"
    sys.exit(main(url, int(sys.argv[2]) if len(sys.argv) > 2 else 50))
