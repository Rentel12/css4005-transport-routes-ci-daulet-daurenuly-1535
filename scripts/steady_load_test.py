"""Generate time-stamped steady-load evidence and charts from a live endpoint."""

import argparse
import csv
import json
import math
import ssl
import statistics
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

if __package__:
    from .kubectl_utils import run_kubectl
else:
    from kubectl_utils import run_kubectl


def percentile(values: list[float], value: float) -> float:
    if not values:
        return 0
    ordered = sorted(values)
    position = (len(ordered) - 1) * value
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def request_failed(status: int) -> bool:
    return not 200 <= status < 300


def request(url: str, scheduled: float, ssl_context: ssl.SSLContext | None = None) -> dict:
    started = time.monotonic()
    status = 0
    error = ""
    try:
        with urllib.request.urlopen(url, timeout=10, context=ssl_context) as response:  # noqa: S310
            status = response.status
            response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.read()
    except (TimeoutError, urllib.error.URLError) as exc:
        error = type(exc).__name__
    ended = time.monotonic()
    return {
        "scheduled_s": scheduled,
        "elapsed_s": ended - started,
        "latency_ms": (ended - started) * 1000,
        "status": status,
        "error": error,
    }


def capture_kubernetes(path: Path, stop: threading.Event) -> None:
    with path.open("w", encoding="utf-8") as output:
        while not stop.is_set():
            sampled_at = datetime.now(UTC).isoformat()
            result = run_kubectl(
                "get",
                "nodes,pods,hpa",
                "-A",
                "-o",
                "json",
                check=False,
                capture_output=True,
            )
            sample = {
                "timestamp": sampled_at,
                "returncode": result.returncode,
                "objects": json.loads(result.stdout) if result.returncode == 0 else None,
                "error": result.stderr.strip() if result.returncode else "",
            }
            output.write(json.dumps(sample) + "\n")
            output.flush()
            stop.wait(10)


def write_svg(path: Path, results: list[dict], duration: int) -> None:
    buckets = max(1, math.ceil(duration / 10))
    latency_by_bucket: list[list[float]] = [[] for _ in range(buckets)]
    errors_by_bucket = [0 for _ in range(buckets)]
    requests_by_bucket = [0 for _ in range(buckets)]
    for row in results:
        slot = min(buckets - 1, int(row["scheduled_s"] // 10))
        requests_by_bucket[slot] += 1
        latency_by_bucket[slot].append(row["latency_ms"])
        if request_failed(row["status"]):
            errors_by_bucket[slot] += 1

    width, height, margin = 960, 520, 48
    max_latency = max((percentile(values, 0.95) for values in latency_by_bucket if values), default=1)
    max_errors = max(errors_by_bucket, default=1) or 1
    points = []
    for index, values in enumerate(latency_by_bucket):
        x = margin + index * (width - 2 * margin) / max(1, buckets - 1)
        p95 = percentile(values, 0.95) if values else 0
        y = height - margin - p95 / max_latency * (height - 2 * margin)
        points.append(f"{x:.1f},{y:.1f}")
    error_points = []
    for index, errors in enumerate(errors_by_bucket):
        x = margin + index * (width - 2 * margin) / max(1, buckets - 1)
        y = height - margin - errors / max_errors * (height - 2 * margin)
        error_points.append(f"{x:.1f},{y:.1f}")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="white"/>
<text x="{margin}" y="28" font-size="18">Observed steady load: per-10s p95 latency and non-2xx responses</text>
<line x1="{margin}" y1="{height - margin}" x2="{width - margin}" y2="{height - margin}" stroke="#444"/>
<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height - margin}" stroke="#444"/>
<polyline fill="none" stroke="#1464a5" stroke-width="2" points="{" ".join(points)}"/>
<polyline fill="none" stroke="#c53b3b" stroke-width="2" points="{" ".join(error_points)}"/>
<text x="{margin}" y="{height - 12}" font-size="13">Blue: p95 ms; red: non-2xx requests; 10s buckets.</text>
</svg>"""
    path.write_text(svg, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="For example http://ALB_DNS/readyz")
    parser.add_argument("--rps", type=int, default=2)
    parser.add_argument("--duration", type=int, default=300, help="Test duration in seconds")
    parser.add_argument("--out", type=Path, default=Path("evidence/steady-load"))
    parser.add_argument("--capture-kubernetes", action="store_true")
    parser.add_argument(
        "--allow-self-signed",
        action="store_true",
        help="Disable certificate verification for an explicitly selected self-signed demo endpoint.",
    )
    args = parser.parse_args()
    if args.rps < 1 or args.rps > 100 or args.duration < 1:
        parser.error("rps must be 1..100 and duration must be positive")
    parsed_url = urlparse(args.url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        parser.error("--url must be an absolute http or https URL")
    if args.allow_self_signed and parsed_url.scheme != "https":
        parser.error("--allow-self-signed is only valid with an https URL")

    args.out.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    monitor = None
    if args.capture_kubernetes:
        monitor = threading.Thread(target=capture_kubernetes, args=(args.out / "kubernetes.jsonl", stop), daemon=True)
        monitor.start()

    start = time.monotonic()
    count = args.rps * args.duration
    results = []
    ssl_context = ssl._create_unverified_context() if args.allow_self_signed else None  # noqa: S323
    with ThreadPoolExecutor(max_workers=min(100, max(4, args.rps * 2))) as pool:
        futures = []
        for index in range(count):
            scheduled = index / args.rps
            delay = start + scheduled - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            futures.append(pool.submit(request, args.url, scheduled, ssl_context))
        results = [future.result() for future in futures]
    stop.set()
    if monitor:
        monitor.join(timeout=15)

    results.sort(key=lambda result: result["scheduled_s"])
    csv_path = args.out / "requests.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    latencies = [result["latency_ms"] for result in results]
    failures = sum(request_failed(result["status"]) for result in results)
    summary = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "url": args.url,
        "rps_target": args.rps,
        "duration_seconds": args.duration,
        "requests": len(results),
        "successful_requests": len(results) - failures,
        "non_2xx_or_transport_errors": failures,
        "http_5xx_or_transport_errors": sum(result["status"] >= 500 or result["status"] == 0 for result in results),
        "latency_ms_mean": statistics.mean(latencies) if latencies else 0,
        "latency_ms_p95": percentile(latencies, 0.95),
        "latency_ms_p99": percentile(latencies, 0.99),
        "evidence_is_live_measurement": True,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    write_svg(args.out / "steady-load.svg", results, args.duration)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
