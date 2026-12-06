from __future__ import annotations

import argparse
import random
import socket
import time

import zmq

from constPipe import BIND_HOST, PORT1, PORT2


def run_source(
    source_id: str,
    bind_host: str,
    port: str,
    num_tasks: int,
    delay: float,
    mode: str,
    startup_wait: float,
) -> None:
    context = zmq.Context()
    sock = context.socket(zmq.PUSH)
    sock.setsockopt(zmq.LINGER, 2000)

    endpoint = f"tcp://{bind_host}:{port}"
    sock.bind(endpoint)

    hostname = socket.gethostname()
    print(f"[Source {source_id}] Host: {hostname}")
    print(f"[Source {source_id}] PUSH em {endpoint} | tarefas={num_tasks} | modo={mode} | delay={delay}s")

    if startup_wait > 0:
        print(f"[Source {source_id}] Aguardando {startup_wait:.1f}s para workers se conectarem...")
        time.sleep(startup_wait)

    try:
        for seq in range(1, num_tasks + 1):
            workload = random.randint(10, 100)
            if mode == "compute":
                task_type = "primes" if seq % 2 == 1 else "hash_pow"
            else:
                task_type = "sleep"

            task = {
                "task_id": f"src{source_id}-{seq:03d}",
                "source_id": source_id,
                "source_host": hostname,
                "task_type": task_type,
                "workload": workload,
                "created_at": round(time.time(), 6),
            }
            sock.send_json(task)
            print(
                f"[Source {source_id}] Enviada {task['task_id']} "
                f"(type={task_type}, workload={workload})"
            )
            if delay > 0 and seq < num_tasks:
                time.sleep(delay)

        print(f"[Source {source_id}] Todas as {num_tasks} tarefas foram enfileiradas.")
    except KeyboardInterrupt:
        print(f"\n[Source {source_id}] Interrompida pelo usuario (Ctrl+C).")
    finally:
        sock.close()
        context.term()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Produtor de tarefas ZeroMQ Pipeline PUSH (baseado na Fig. 4.23)."
    )
    parser.add_argument(
        "source_id",
        help="Identificador da fonte (ex: 1 usa PORT1, 2 usa PORT2)",
    )
    parser.add_argument("--bind", default=BIND_HOST, help=f"Endereco de bind (padrao: {BIND_HOST})")
    parser.add_argument(
        "--port",
        default=None,
        help=f"Porta TCP (padrao: {PORT1} para source_id=1, {PORT2} caso contrario)",
    )
    parser.add_argument(
        "--tasks",
        type=int,
        default=20,
        help="Quantidade de tarefas a gerar (padrao: 20)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Intervalo em segundos entre envios (padrao: 0.25)",
    )
    parser.add_argument(
        "--mode",
        choices=["compute", "sleep"],
        default="compute",
        help="Tipo de carga: 'compute' (primos/SHA-256) ou 'sleep' (original da Fig. 4.23)",
    )
    parser.add_argument(
        "--startup-wait",
        type=float,
        default=1.0,
        help="Espera inicial em segundos antes do envio da primeira tarefa (padrao: 1.0)",
    )
    args = parser.parse_args()

    port = args.port if args.port else (PORT1 if args.source_id == "1" else PORT2)
    run_source(
        args.source_id,
        args.bind,
        port,
        args.tasks,
        args.delay,
        args.mode,
        args.startup_wait,
    )


if __name__ == "__main__":
    main()
