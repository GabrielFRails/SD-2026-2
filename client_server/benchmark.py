import argparse
import csv
from datetime import date, datetime, timedelta
import math
from pathlib import Path
import random
import statistics
from threading import Thread
import time

import client_single_thread as client


PAIRS = ["USDBRL", "EURBRL", "CNYBRL"]
OPERATIONS = ["quote", "convert", "settlement", "market"]


def positive_int(value):
    parsed_value = int(value)
    if parsed_value <= 0:
        raise argparse.ArgumentTypeError("o valor deve ser maior que zero")
    return parsed_value


def non_negative_int(value):
    parsed_value = int(value)
    if parsed_value < 0:
        raise argparse.ArgumentTypeError("o valor nao pode ser negativo")
    return parsed_value


def generate_requests(request_count, seed):
    random_generator = random.Random(seed)
    requests = []

    for _ in range(request_count):
        operation = random_generator.choice(OPERATIONS)

        if operation == "quote":
            request = {
                "operation": operation,
                "pair": random_generator.choice(PAIRS),
                "side": random_generator.choice(["buy", "sell"]),
                "notional": round(random_generator.uniform(1_000, 100_000), 2),
            }
        elif operation == "convert":
            request = {
                "operation": operation,
                "pair": random_generator.choice(PAIRS),
                "amount": round(random_generator.uniform(1_000, 100_000), 2),
            }
        elif operation == "settlement":
            trade_date = date(2026, 1, 1) + timedelta(
                days=random_generator.randint(0, 364)
            )
            request = {
                "operation": operation,
                "trade_date": trade_date.isoformat(),
            }
        else:
            request = {"operation": operation}

        requests.append(request)

    return requests


def measure_request(index, request):
    start = time.perf_counter()

    try:
        response = client.send_request(request)
        success = bool(response.get("ok"))
        error = "" if success else response.get("error", "resposta sem sucesso")
    except Exception as request_error:
        success = False
        error = str(request_error)

    latency_ms = (time.perf_counter() - start) * 1_000
    return {
        "request_index": index,
        "operation": request["operation"],
        "latency_ms": round(latency_ms, 6),
        "success": success,
        "error": error,
    }


def run_single_thread(requests):
    return [
        measure_request(index, request)
        for index, request in enumerate(requests, start=1)
    ]


def run_multi_thread(requests, concurrency):
    results = [None] * len(requests)

    def request_worker(index, request):
        results[index] = measure_request(index + 1, request)

    for batch_start in range(0, len(requests), concurrency):
        batch = requests[batch_start:batch_start + concurrency]
        threads = [
            Thread(
                target=request_worker,
                args=(batch_start + offset, request),
            )
            for offset, request in enumerate(batch)
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()

    return results


def run_requests(requests, client_mode, concurrency):
    start = time.perf_counter()

    if client_mode == "single":
        results = run_single_thread(requests)
    else:
        results = run_multi_thread(requests, concurrency)

    total_seconds = time.perf_counter() - start
    return results, total_seconds


def percentile_95(values):
    ordered_values = sorted(values)
    index = max(0, math.ceil(len(ordered_values) * 0.95) - 1)
    return ordered_values[index]


def summarize(results, total_seconds):
    successful_latencies = [
        result["latency_ms"] for result in results if result["success"]
    ]
    successes = len(successful_latencies)
    errors = len(results) - successes

    if successful_latencies:
        mean_ms = statistics.mean(successful_latencies)
        median_ms = statistics.median(successful_latencies)
        p95_ms = percentile_95(successful_latencies)
        max_ms = max(successful_latencies)
    else:
        mean_ms = median_ms = p95_ms = max_ms = 0

    return {
        "total_seconds": round(total_seconds, 6),
        "throughput_rps": round(len(results) / total_seconds, 3),
        "latency_mean_ms": round(mean_ms, 6),
        "latency_median_ms": round(median_ms, 6),
        "latency_p95_ms": round(p95_ms, 6),
        "latency_max_ms": round(max_ms, 6),
        "successes": successes,
        "errors": errors,
    }


def append_csv(output_path, rows, fieldnames):
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not path.exists() or path.stat().st_size == 0

    with path.open("a", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        if needs_header:
            writer.writeheader()
        writer.writerows(rows)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Benchmark do cliente-servidor FX spot."
    )
    parser.add_argument("--scenario", default="benchmark", help="Nome do cenario medido.")
    parser.add_argument(
        "--client-mode",
        choices=["single", "multi"],
        default="multi",
        help="Executa requisicoes em sequencia ou em threads.",
    )
    parser.add_argument("--requests", type=positive_int, default=1_000)
    parser.add_argument("--concurrency", type=positive_int, default=20)
    parser.add_argument("--repetitions", type=positive_int, default=5)
    parser.add_argument("--warmup", type=non_negative_int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--host", default=client.HOST)
    parser.add_argument("--port", type=positive_int, default=client.PORT)
    parser.add_argument("--raw-output", default="results/requests.csv")
    parser.add_argument("--summary-output", default="results/summary.csv")
    return parser.parse_args()


def main():
    args = parse_args()
    client.HOST = args.host
    client.PORT = args.port
    concurrency = 1 if args.client_mode == "single" else args.concurrency
    requests = generate_requests(args.requests, args.seed)

    if args.warmup:
        warmup_requests = generate_requests(args.warmup, args.seed + 1)
        run_requests(warmup_requests, args.client_mode, concurrency)

    raw_fieldnames = [
        "timestamp",
        "scenario",
        "repetition",
        "client_mode",
        "concurrency",
        "seed",
        "request_index",
        "operation",
        "latency_ms",
        "success",
        "error",
    ]
    summary_fieldnames = [
        "timestamp",
        "scenario",
        "repetition",
        "client_mode",
        "request_count",
        "concurrency",
        "seed",
        "total_seconds",
        "throughput_rps",
        "latency_mean_ms",
        "latency_median_ms",
        "latency_p95_ms",
        "latency_max_ms",
        "successes",
        "errors",
    ]

    for repetition in range(1, args.repetitions + 1):
        timestamp = datetime.now().isoformat(timespec="seconds")
        results, total_seconds = run_requests(
            requests,
            args.client_mode,
            concurrency,
        )
        summary = summarize(results, total_seconds)

        raw_rows = [
            {
                "timestamp": timestamp,
                "scenario": args.scenario,
                "repetition": repetition,
                "client_mode": args.client_mode,
                "concurrency": concurrency,
                "seed": args.seed,
                **result,
            }
            for result in results
        ]
        summary_row = {
            "timestamp": timestamp,
            "scenario": args.scenario,
            "repetition": repetition,
            "client_mode": args.client_mode,
            "request_count": args.requests,
            "concurrency": concurrency,
            "seed": args.seed,
            **summary,
        }

        append_csv(args.raw_output, raw_rows, raw_fieldnames)
        append_csv(args.summary_output, [summary_row], summary_fieldnames)

        print(
            f"Repetition {repetition}: "
            f"{summary['total_seconds']}s, "
            f"{summary['throughput_rps']} req/s, "
            f"{summary['successes']} successes, "
            f"{summary['errors']} errors"
        )


if __name__ == "__main__":
    main()
