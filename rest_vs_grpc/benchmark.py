"""Empirical benchmark comparing the RESTful (Flask/HTTP 1.1/JSON) and
gRPC (HTTP/2/Protocol Buffers) implementations of EmployeeService.

Runs both reference services locally in isolated subprocesses and measures:
1. Serialized payload size (JSON vs Protocol Buffers) for 1, 2, 50, and 500 records.
2. Sequential latency (mean, median, p95, p99) and throughput for:
   - GET single employee / GetEmployeeDataFromID
   - GET all employees / ListAllEmployees
   - Full CRUD cycle (Create -> Get -> Update -> Delete)
   Comparing REST without keep-alive (as in the original client), REST with
   HTTP/1.1 keep-alive (requests.Session), and gRPC over HTTP/2.
3. Concurrent throughput & latency (10 worker threads x 100 requests = 1000 reqs)
   comparing REST (threaded Flask + Session per thread) vs gRPC (single shared
   HTTP/2 multiplexed channel).
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import sys
import time

import grpc
import requests

BASE_DIR = Path(__file__).resolve().parent
GRPC_PYTHON_DIR = BASE_DIR / "grpc" / "python"
REST_DIR = BASE_DIR / "restful"

sys.path.insert(0, str(GRPC_PYTHON_DIR))
import EmployeeService_pb2  # noqa: E402
import EmployeeService_pb2_grpc  # noqa: E402


REST_HOST = "127.0.0.1"
REST_PORT = 15678
GRPC_HOST = "127.0.0.1"
GRPC_PORT = 50151


def wait_for_port(host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            if sock.connect_ex((host, port)) == 0:
                return
        time.sleep(0.05)
    raise RuntimeError(f"Service on {host}:{port} did not become ready in {timeout}s")


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    k = (len(sorted_values) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_values) - 1)
    if f == c:
        return sorted_values[f]
    return sorted_values[f] + (sorted_values[c] - sorted_values[f]) * (k - f)


def summarize(latencies_ms: list[float], total_elapsed_s: float) -> dict[str, float]:
    s = sorted(latencies_ms)
    return {
        "n": len(s),
        "mean_ms": statistics.mean(s),
        "p50_ms": percentile(s, 50),
        "p95_ms": percentile(s, 95),
        "p99_ms": percentile(s, 99),
        "throughput_rps": len(s) / total_elapsed_s if total_elapsed_s > 0 else 0.0,
    }


def measure_payload_sizes() -> list[dict]:
    results = []

    # Single employee (same logical fields in both models)
    single_dict = {"id": 101, "name": "Saravanan S", "title": "Technical Leader"}
    single_json_compact = json.dumps(single_dict, separators=(",", ":")).encode("utf-8")
    single_json_flask = json.dumps({"emp": [single_dict]}).encode("utf-8")
    single_proto = EmployeeService_pb2.EmployeeData(
        id=101, name="Saravanan S", title="Technical Leader"
    ).SerializeToString()

    results.append({
        "case": "Single employee",
        "json_compact_bytes": len(single_json_compact),
        "json_service_bytes": len(single_json_flask),
        "protobuf_bytes": len(single_proto),
        "reduction_vs_compact_pct": (1 - len(single_proto) / len(single_json_compact)) * 100,
        "reduction_vs_service_pct": (1 - len(single_proto) / len(single_json_flask)) * 100,
    })

    for count in (2, 50, 500):
        emps = [
            {
                "id": 100 + i,
                "name": f"Employee Name {i}",
                "title": "Senior Software Engineer",
            }
            for i in range(count)
        ]
        json_compact = json.dumps({"emps": emps}, separators=(",", ":")).encode("utf-8")
        json_service = json.dumps({"emps": emps}).encode("utf-8")
        proto_list = EmployeeService_pb2.EmployeeDataList(
            employee_data=[
                EmployeeService_pb2.EmployeeData(
                    id=e["id"], name=e["name"], title=e["title"]
                )
                for e in emps
            ]
        ).SerializeToString()

        results.append({
            "case": f"List ({count} employees)",
            "json_compact_bytes": len(json_compact),
            "json_service_bytes": len(json_service),
            "protobuf_bytes": len(proto_list),
            "reduction_vs_compact_pct": (1 - len(proto_list) / len(json_compact)) * 100,
            "reduction_vs_service_pct": (1 - len(proto_list) / len(json_service)) * 100,
        })

    return results


def start_servers() -> tuple[subprocess.Popen, subprocess.Popen]:
    rest_env = os.environ.copy()
    rest_env["REST_HOST"] = REST_HOST
    rest_env["REST_PORT"] = str(REST_PORT)
    rest_proc = subprocess.Popen(
        [sys.executable, str(REST_DIR / "EmployeeService.py")],
        cwd=str(REST_DIR),
        env=rest_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    grpc_env = os.environ.copy()
    grpc_env["GRPC_HOST"] = GRPC_HOST
    grpc_env["GRPC_PORT"] = str(GRPC_PORT)
    grpc_proc = subprocess.Popen(
        [sys.executable, str(GRPC_PYTHON_DIR / "EmployeeService.py")],
        cwd=str(GRPC_PYTHON_DIR),
        env=grpc_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    wait_for_port(REST_HOST, REST_PORT)
    wait_for_port(GRPC_HOST, GRPC_PORT)
    return rest_proc, grpc_proc


def bench_sequential(fn, warmup: int = 20, iterations: int = 300) -> dict[str, float]:
    for _ in range(warmup):
        fn()
    latencies_ms = []
    t_start = time.perf_counter()
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    total_s = time.perf_counter() - t_start
    return summarize(latencies_ms, total_s)


def new_rest_session() -> requests.Session:
    sess = requests.Session()
    sess.trust_env = False
    return sess


def rest_request_no_session(method: str, url: str, **kwargs):
    return requests.request(method, url, proxies={"http": None, "https": None}, **kwargs)


def bench_crud_rest(use_session: bool, iterations: int = 100) -> dict[str, float]:
    base_url = f"http://{REST_HOST}:{REST_PORT}/empdb/employee"
    sess = new_rest_session() if use_session else None

    def call(method: str, url: str, **kwargs):
        if sess is not None:
            return sess.request(method, url, **kwargs)
        return rest_request_no_session(method, url, **kwargs)

    try:
        # Warmup
        for i in range(10):
            emp_id = str(9000 + i)
            call("POST", base_url, json={"id": emp_id, "name": "Bench User", "title": "Dev"}).json()
            call("GET", f"{base_url}/{emp_id}").json()
            call("PUT", f"{base_url}/{emp_id}", json={"title": "Sr Dev"}).json()
            call("DELETE", f"{base_url}/{emp_id}").json()

        latencies_ms = []
        t_start = time.perf_counter()
        for i in range(iterations):
            emp_id = str(10000 + i)
            t0 = time.perf_counter()
            call("POST", base_url, json={"id": emp_id, "name": "Bench User", "title": "Dev"}).json()
            call("GET", f"{base_url}/{emp_id}").json()
            call("PUT", f"{base_url}/{emp_id}", json={"title": "Sr Dev"}).json()
            call("DELETE", f"{base_url}/{emp_id}").json()
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        total_s = time.perf_counter() - t_start
        return summarize(latencies_ms, total_s)
    finally:
        if sess is not None:
            sess.close()


def bench_crud_grpc(stub, iterations: int = 100) -> dict[str, float]:
    for i in range(10):
        emp_id = 9000 + i
        stub.CreateEmployee(EmployeeService_pb2.EmployeeData(id=emp_id, name="Bench User", title="Dev"))
        stub.GetEmployeeDataFromID(EmployeeService_pb2.EmployeeID(id=emp_id))
        stub.UpdateEmployeeTitle(EmployeeService_pb2.EmployeeTitleUpdate(id=emp_id, title="Sr Dev"))
        stub.DeleteEmployee(EmployeeService_pb2.EmployeeID(id=emp_id))

    latencies_ms = []
    t_start = time.perf_counter()
    for i in range(iterations):
        emp_id = 10000 + i
        t0 = time.perf_counter()
        stub.CreateEmployee(EmployeeService_pb2.EmployeeData(id=emp_id, name="Bench User", title="Dev"))
        stub.GetEmployeeDataFromID(EmployeeService_pb2.EmployeeID(id=emp_id))
        stub.UpdateEmployeeTitle(EmployeeService_pb2.EmployeeTitleUpdate(id=emp_id, title="Sr Dev"))
        stub.DeleteEmployee(EmployeeService_pb2.EmployeeID(id=emp_id))
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    total_s = time.perf_counter() - t_start
    return summarize(latencies_ms, total_s)


def bench_concurrent_rest(workers: int = 10, per_worker: int = 100) -> dict[str, float]:
    url = f"http://{REST_HOST}:{REST_PORT}/empdb/employee/201"

    def worker() -> list[float]:
        lats = []
        with new_rest_session() as sess:
            for _ in range(per_worker):
                t0 = time.perf_counter()
                resp = sess.get(url)
                resp.json()
                lats.append((time.perf_counter() - t0) * 1000.0)
        return lats

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        all_lats = [lat for sub in pool.map(lambda _: worker(), range(workers)) for lat in sub]
    total_s = time.perf_counter() - t_start
    return summarize(all_lats, total_s)


def bench_concurrent_grpc(channel, workers: int = 10, per_worker: int = 100) -> dict[str, float]:
    stub = EmployeeService_pb2_grpc.EmployeeServiceStub(channel)
    req = EmployeeService_pb2.EmployeeID(id=201)

    def worker() -> list[float]:
        lats = []
        for _ in range(per_worker):
            t0 = time.perf_counter()
            stub.GetEmployeeDataFromID(req)
            lats.append((time.perf_counter() - t0) * 1000.0)
        return lats

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        all_lats = [lat for sub in pool.map(lambda _: worker(), range(workers)) for lat in sub]
    total_s = time.perf_counter() - t_start
    return summarize(all_lats, total_s)


def main() -> None:
    print("=== 1. Payload Size Comparison (JSON vs Protocol Buffers) ===")
    payload_results = measure_payload_sizes()
    for row in payload_results:
        print(
            f"{row['case']:22s} | JSON compact: {row['json_compact_bytes']:6d} B | "
            f"JSON service: {row['json_service_bytes']:6d} B | "
            f"Protobuf: {row['protobuf_bytes']:6d} B | "
            f"Reduction: {row['reduction_vs_compact_pct']:5.1f}% (vs compact) / "
            f"{row['reduction_vs_service_pct']:5.1f}% (vs service)"
        )

    rest_proc, grpc_proc = start_servers()
    try:
        base_url = f"http://{REST_HOST}:{REST_PORT}/empdb/employee"
        channel = grpc.insecure_channel(
            f"{GRPC_HOST}:{GRPC_PORT}",
            options=[("grpc.enable_http_proxy", 0)],
        )
        stub = EmployeeService_pb2_grpc.EmployeeServiceStub(channel)

        rest_session = new_rest_session()

        print("\n=== 2. Sequential Latency & Throughput (300 requests, 20 warmup) ===")
        seq_results = {
            "GET single | REST (no Session)": bench_sequential(
                lambda: rest_request_no_session("GET", f"{base_url}/201").json()
            ),
            "GET single | REST (Keep-Alive)": bench_sequential(
                lambda: rest_session.get(f"{base_url}/201").json()
            ),
            "GET single | gRPC (HTTP/2)": bench_sequential(
                lambda: stub.GetEmployeeDataFromID(EmployeeService_pb2.EmployeeID(id=201))
            ),
            "GET all    | REST (no Session)": bench_sequential(
                lambda: rest_request_no_session("GET", base_url).json()
            ),
            "GET all    | REST (Keep-Alive)": bench_sequential(
                lambda: rest_session.get(base_url).json()
            ),
            "GET all    | gRPC (HTTP/2)": bench_sequential(
                lambda: stub.ListAllEmployees(EmployeeService_pb2.EmptyMessage())
            ),
        }

        for label, m in seq_results.items():
            print(
                f"{label:32s} | mean={m['mean_ms']:6.3f} ms | "
                f"p50={m['p50_ms']:6.3f} ms | p95={m['p95_ms']:6.3f} ms | "
                f"p99={m['p99_ms']:6.3f} ms | rps={m['throughput_rps']:8.1f}"
            )

        rest_session.close()

        print("\n=== 3. Full CRUD Cycle (Create->Get->Update->Delete, 100 cycles) ===")
        crud_results = {
            "CRUD cycle | REST (no Session)": bench_crud_rest(use_session=False, iterations=100),
            "CRUD cycle | REST (Keep-Alive)": bench_crud_rest(use_session=True, iterations=100),
            "CRUD cycle | gRPC (HTTP/2)": bench_crud_grpc(stub, iterations=100),
        }
        for label, m in crud_results.items():
            print(
                f"{label:32s} | mean={m['mean_ms']:6.3f} ms | "
                f"p50={m['p50_ms']:6.3f} ms | p95={m['p95_ms']:6.3f} ms | "
                f"p99={m['p99_ms']:6.3f} ms | cycles/s={m['throughput_rps']:7.1f}"
            )

        print("\n=== 4. Concurrent Reads (10 threads x 100 reqs = 1000 reqs) ===")
        conc_results = {
            "Concurrent | REST (Keep-Alive)": bench_concurrent_rest(workers=10, per_worker=100),
            "Concurrent | gRPC (HTTP/2 mux)": bench_concurrent_grpc(channel, workers=10, per_worker=100),
        }
        for label, m in conc_results.items():
            print(
                f"{label:32s} | mean={m['mean_ms']:6.3f} ms | "
                f"p50={m['p50_ms']:6.3f} ms | p95={m['p95_ms']:6.3f} ms | "
                f"p99={m['p99_ms']:6.3f} ms | rps={m['throughput_rps']:8.1f}"
            )

        channel.close()
    finally:
        rest_proc.terminate()
        grpc_proc.terminate()
        rest_proc.wait(timeout=5)
        grpc_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
