"""Runs end-to-end functional verification of both original reference clients
(RESTful and gRPC) against their respective local servers.
"""

import os
from pathlib import Path
import socket
import subprocess
import sys
import time

BASE_DIR = Path(__file__).resolve().parent
REST_DIR = BASE_DIR / "restful"
GRPC_PYTHON_DIR = BASE_DIR / "grpc" / "python"

REST_HOST, REST_PORT = "127.0.0.1", 15679
GRPC_HOST, GRPC_PORT = "127.0.0.1", 50152


def wait_for_port(host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            if sock.connect_ex((host, port)) == 0:
                return
        time.sleep(0.05)
    raise RuntimeError(f"Service on {host}:{port} did not become ready")


def clean_proxy_env(extra: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(var, None)
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env.update(extra)
    return env


def verify_rest() -> None:
    print("=== Verifying RESTful-WS-Example ===")
    env = clean_proxy_env({"REST_HOST": REST_HOST, "REST_PORT": str(REST_PORT)})
    server = subprocess.Popen(
        [sys.executable, str(REST_DIR / "EmployeeService.py")],
        cwd=str(REST_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_for_port(REST_HOST, REST_PORT)
        result = subprocess.run(
            [sys.executable, str(REST_DIR / "EmployeeServiceClient.py")],
            cwd=str(REST_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        print(result.stdout.strip())
    finally:
        server.terminate()
        server.wait(timeout=5)


def verify_grpc() -> None:
    print("\n=== Verifying gRPC-WS-Example ===")
    env = clean_proxy_env({"GRPC_HOST": GRPC_HOST, "GRPC_PORT": str(GRPC_PORT)})
    server = subprocess.Popen(
        [sys.executable, str(GRPC_PYTHON_DIR / "EmployeeService.py")],
        cwd=str(GRPC_PYTHON_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_for_port(GRPC_HOST, GRPC_PORT)
        result = subprocess.run(
            [sys.executable, str(GRPC_PYTHON_DIR / "EmployeeClient.py")],
            cwd=str(GRPC_PYTHON_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        print(result.stdout.strip())
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    verify_rest()
    verify_grpc()
