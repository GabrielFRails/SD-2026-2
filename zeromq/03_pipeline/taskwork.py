from __future__ import annotations

import argparse
import hashlib
import math
import socket
import time

import zmq

from constPipe import PORT1, PORT2, SINK_HOST, SINK_PORT, SRC1, SRC2


def count_primes_up_to(limit: int) -> int:
    if limit < 2:
        return 0
    sieve = bytearray(b"\x01") * (limit + 1)
    sieve[0:2] = b"\x00\x00"
    for n in range(2, int(math.isqrt(limit)) + 1):
        if sieve[n]:
            sieve[n * n : limit + 1 : n] = b"\x00" * ((limit - n * n) // n + 1)
    return sum(sieve)


def solve_hash_pow(task_id: str, difficulty_iters: int) -> dict:
    """Executa rodadas de SHA-256 proporcionais ao workload para simular trabalho real de CPU."""
    digest = task_id.encode("utf-8")
    for i in range(difficulty_iters):
        digest = hashlib.sha256(digest + str(i).encode("utf-8")).digest()
    return {
        "iterations": difficulty_iters,
        "hash_prefix": digest.hex()[:12],
    }


def execute_task(task: dict) -> dict:
    task_type = str(task.get("task_type", "sleep"))
    workload = int(task.get("workload", 10))
    task_id = str(task.get("task_id", "unknown"))

    if task_type == "primes":
        limit = workload * 1500
        primes_found = count_primes_up_to(limit)
        return {"limit": limit, "primes_found": primes_found}
    if task_type == "hash_pow":
        iterations = workload * 250
        return solve_hash_pow(task_id, iterations)

    # Modo classico da Fig. 4.23
    sleep_sec = workload * 0.01
    time.sleep(sleep_sec)
    return {"slept_seconds": round(sleep_sec, 3)}


def format_endpoint(host_port: str) -> str:
    if host_port.startswith("tcp://"):
        return host_port
    return f"tcp://{host_port}"


def run_worker(
    worker_id: str,
    sources: list[str],
    sink_endpoint: str | None,
    max_tasks: int,
) -> None:
    context = zmq.Context()

    receiver = context.socket(zmq.PULL)
    receiver.setsockopt(zmq.LINGER, 0)
    for src in sources:
        receiver.connect(format_endpoint(src))

    sender = None
    if sink_endpoint:
        sender = context.socket(zmq.PUSH)
        sender.setsockopt(zmq.LINGER, 2000)
        sender.connect(format_endpoint(sink_endpoint))

    hostname = socket.gethostname()
    processed = 0
    total_work_ms = 0.0

    print(f"[Worker {worker_id}] Host: {hostname}")
    print(f"[Worker {worker_id}] PULL conectado a: {', '.join(format_endpoint(s) for s in sources)}")
    if sink_endpoint:
        print(f"[Worker {worker_id}] PUSH de resultados para Sink: {format_endpoint(sink_endpoint)}")
    else:
        print(f"[Worker {worker_id}] Modo sem Sink (--no-sink)")
    print(f"[Worker {worker_id}] Aguardando tarefas (Ctrl+C para sair)...\n")

    try:
        while max_tasks == 0 or processed < max_tasks:
            task = receiver.recv_json()
            t0 = time.perf_counter()
            output = execute_task(task)
            duration_ms = (time.perf_counter() - t0) * 1000.0
            finished_at = time.time()

            processed += 1
            total_work_ms += duration_ms

            result = {
                "task_id": task.get("task_id"),
                "source_id": task.get("source_id"),
                "source_host": task.get("source_host"),
                "task_type": task.get("task_type"),
                "workload": task.get("workload"),
                "created_at": task.get("created_at"),
                "worker_id": worker_id,
                "worker_host": hostname,
                "duration_ms": round(duration_ms, 2),
                "finished_at": round(finished_at, 6),
                "output": output,
            }

            print(
                f"[Worker {worker_id}] Processada {result['task_id']} "
                f"(src={result['source_id']}, type={result['task_type']}, "
                f"workload={result['workload']}, tempo={duration_ms:.2f} ms) -> {output}"
            )

            if sender is not None:
                sender.send_json(result)
    except KeyboardInterrupt:
        print(f"\n[Worker {worker_id}] Interrompido pelo usuario (Ctrl+C).")
    finally:
        receiver.close()
        if sender is not None:
            sender.close()
        context.term()
        avg_ms = total_work_ms / processed if processed else 0.0
        print(
            f"[Worker {worker_id}] Encerrado. Tarefas processadas: {processed} "
            f"(tempo medio: {avg_ms:.2f} ms)"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Worker ZeroMQ Pipeline PULL/PUSH (baseado na Fig. 4.23)."
    )
    parser.add_argument("worker_id", help="Identificador deste worker (ex: w1, w2)")
    parser.add_argument(
        "--sources",
        nargs="+",
        default=[f"{SRC1}:{PORT1}", f"{SRC2}:{PORT2}"],
        help=f"Lista de fontes host:port (padrao: {SRC1}:{PORT1} {SRC2}:{PORT2})",
    )
    parser.add_argument(
        "--sink",
        default=f"{SINK_HOST}:{SINK_PORT}",
        help=f"Endereco host:port do Sink (padrao: {SINK_HOST}:{SINK_PORT})",
    )
    parser.add_argument(
        "--no-sink",
        action="store_true",
        help="Nao envia resultados para um Sink (comportamento minimo da Fig. 4.23)",
    )
    parser.add_argument(
        "--max-tasks",
        type=int,
        default=0,
        help="Numero maximo de tarefas antes de sair (0 = infinito, padrao: 0)",
    )
    args = parser.parse_args()

    sink_ep = None if args.no_sink else args.sink
    run_worker(args.worker_id, args.sources, sink_ep, args.max_tasks)


if __name__ == "__main__":
    main()
