from __future__ import annotations

import argparse
import socket
import time
from collections import Counter, defaultdict

import zmq

from constPipe import BIND_HOST, SINK_PORT


def run_sink(bind_host: str, port: str, expected: int) -> None:
    context = zmq.Context()
    sock = context.socket(zmq.PULL)
    sock.setsockopt(zmq.LINGER, 0)

    endpoint = f"tcp://{bind_host}:{port}"
    sock.bind(endpoint)

    hostname = socket.gethostname()
    print(f"[Sink] Host: {hostname}")
    print(f"[Sink] PULL aguardando resultados em {endpoint}")
    limit_desc = f"{expected} resultados" if expected > 0 else "continuo (Ctrl+C para relatorio)"
    print(f"[Sink] Modo: {limit_desc}\n")

    total = 0
    by_worker: Counter[str] = Counter()
    by_source: Counter[str] = Counter()
    by_type: Counter[str] = Counter()
    work_ms_by_worker: defaultdict[str, float] = defaultdict(float)
    all_durations_ms: list[float] = []
    first_received_at: float | None = None
    last_received_at: float | None = None

    try:
        while expected == 0 or total < expected:
            res = sock.recv_json()
            now = time.perf_counter()
            if first_received_at is None:
                first_received_at = now
            last_received_at = now

            total += 1
            worker_key = f"{res.get('worker_id')}@{res.get('worker_host')}"
            source_key = f"src{res.get('source_id')}@{res.get('source_host')}"
            task_type = str(res.get("task_type", "?"))
            duration_ms = float(res.get("duration_ms", 0.0))

            by_worker[worker_key] += 1
            by_source[source_key] += 1
            by_type[task_type] += 1
            work_ms_by_worker[worker_key] += duration_ms
            all_durations_ms.append(duration_ms)

            print(
                f"[Sink #{total:03d}] {res.get('task_id')} ({task_type}) "
                f"por {worker_key} em {duration_ms:.2f} ms -> {res.get('output')}"
            )
    except KeyboardInterrupt:
        print("\n[Sink] Interrompido pelo usuario (Ctrl+C).")
    finally:
        sock.close()
        context.term()

        print("\n=== Relatorio Consolidado do Pipeline (Sink) ===")
        print(f"Total de resultados coletados: {total}")
        if total > 0:
            avg_ms = sum(all_durations_ms) / total
            elapsed_s = (
                (last_received_at - first_received_at)
                if first_received_at is not None and last_received_at is not None
                else 0.0
            )
            throughput = total / elapsed_s if elapsed_s > 0 else 0.0
            print(f"Tempo de processamento medio por tarefa: {avg_ms:.2f} ms (min={min(all_durations_ms):.2f}, max={max(all_durations_ms):.2f})")
            print(f"Janela de coleta: {elapsed_s:.2f} s | Throughput: {throughput:.2f} tarefas/s")
            print("\nDistribuicao por Worker (balanceamento de carga):")
            for w_key, cnt in by_worker.most_common():
                pct = (cnt / total) * 100.0
                w_avg = work_ms_by_worker[w_key] / cnt
                print(f"  - {w_key}: {cnt} tarefas ({pct:.1f}%), tempo medio {w_avg:.2f} ms")
            print("\nDistribuicao por Fonte:")
            for s_key, cnt in by_source.most_common():
                print(f"  - {s_key}: {cnt} tarefas")
            print("\nDistribuicao por Tipo de Tarefa:")
            for t_key, cnt in by_type.most_common():
                print(f"  - {t_key}: {cnt} tarefas")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Coletor (Sink) ZeroMQ Pipeline PULL para consolidacao de resultados."
    )
    parser.add_argument("--bind", default=BIND_HOST, help=f"Endereco de bind (padrao: {BIND_HOST})")
    parser.add_argument("--port", default=SINK_PORT, help=f"Porta TCP do Sink (padrao: {SINK_PORT})")
    parser.add_argument(
        "--expected",
        type=int,
        default=0,
        help="Encerra automaticamente apos N resultados (0 = continuo, padrao: 0)",
    )
    args = parser.parse_args()
    run_sink(args.bind, args.port, args.expected)


if __name__ == "__main__":
    main()
