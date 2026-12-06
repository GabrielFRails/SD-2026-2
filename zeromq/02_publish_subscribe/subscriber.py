from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from collections import Counter

import zmq

from constPS import HOST, PORT


def run_subscriber(
    endpoints: list[str],
    topics: list[str],
    count: int,
    timeout_ms: int,
) -> None:
    context = zmq.Context()
    sock = context.socket(zmq.SUB)
    sock.setsockopt(zmq.LINGER, 0)
    if timeout_ms > 0:
        sock.setsockopt(zmq.RCVTIMEO, timeout_ms)

    for ep in endpoints:
        sock.connect(ep)

    if any(t.upper() == "ALL" for t in topics):
        sock.setsockopt_string(zmq.SUBSCRIBE, "")
        subscribed_label = "ALL (todos os topicos)"
    else:
        for topic in topics:
            sock.setsockopt_string(zmq.SUBSCRIBE, topic.upper())
        subscribed_label = ", ".join(t.upper() for t in topics)

    hostname = socket.gethostname()
    received_by_topic: Counter[str] = Counter()
    last_seq: dict[tuple[str, str], int] = {}
    first_seq: dict[tuple[str, str], int] = {}
    gaps_detected = 0
    latencies_ms: list[float] = []
    total_received = 0

    print(f"[SUB] Host: {hostname}")
    print(f"[SUB] Conectado a: {', '.join(endpoints)}")
    print(f"[SUB] Assinando: {subscribed_label}")
    limit_desc = f"{count} mensagens" if count > 0 else "continuo (Ctrl+C para sair)"
    print(f"[SUB] Modo: {limit_desc}\n")

    try:
        while count == 0 or total_received < count:
            try:
                raw = sock.recv_string()
            except zmq.Again:
                print(
                    f"[SUB] Timeout ({timeout_ms} ms) sem novas mensagens. Encerrando.",
                    file=sys.stderr,
                )
                break

            now = time.time()
            total_received += 1
            topic, _, rest = raw.partition(" ")

            try:
                payload = json.loads(rest)
            except json.JSONDecodeError:
                received_by_topic[topic] += 1
                print(f"[SUB #{total_received}] {raw}")
                continue

            pub_host = str(payload.get("publisher_host", "unknown"))
            seq = int(payload.get("seq", 0))
            sent_at = payload.get("sent_at")
            data = payload.get("data")

            received_by_topic[topic] += 1

            key = (pub_host, topic)
            if key not in first_seq:
                first_seq[key] = seq
            elif seq > last_seq[key] + 1:
                gaps_detected += seq - last_seq[key] - 1
            last_seq[key] = seq

            latency_str = ""
            if isinstance(sent_at, (int, float)):
                lat_ms = (now - sent_at) * 1000.0
                latencies_ms.append(lat_ms)
                latency_str = f" | lat={lat_ms:.1f}ms"

            print(
                f"[SUB #{total_received}] [{topic} #{seq} de {pub_host}{latency_str}] "
                f"{json.dumps(data, ensure_ascii=False)}"
            )
    except KeyboardInterrupt:
        print("\n[SUB] Interrompido pelo usuario (Ctrl+C).")
    finally:
        sock.close()
        context.term()

        print("\n--- Resumo do Subscriber ---")
        print(f"Total recebido: {total_received}")
        print(f"Por topico: {dict(received_by_topic)}")
        if first_seq:
            slow_joiner_skipped = {
                f"{host}:{topic}": seq - 1
                for (host, topic), seq in first_seq.items()
                if seq > 1
            }
            if slow_joiner_skipped:
                print(f"Mensagens anteriores a entrada (slow joiner): {slow_joiner_skipped}")
        print(f"Lacunas durante a execucao: {gaps_detected}")
        if latencies_ms:
            avg_lat = sum(latencies_ms) / len(latencies_ms)
            print(f"Latencia media estimada: {avg_lat:.2f} ms (min={min(latencies_ms):.2f}, max={max(latencies_ms):.2f})")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Subscriber ZeroMQ multi-topico (baseado na Fig. 4.22)."
    )
    parser.add_argument("--host", default=HOST, help=f"IP/host do publisher (padrao: {HOST})")
    parser.add_argument("--port", default=PORT, help=f"Porta do publisher (padrao: {PORT})")
    parser.add_argument(
        "--endpoints",
        nargs="+",
        help="Lista explicita de endpoints tcp://host:port (sobrepoe --host/--port, permite varios publishers)",
    )
    parser.add_argument(
        "--topics",
        nargs="+",
        default=["TIME"],
        help="Topicos a assinar (ex: TIME METRICS SENSOR ALERT ou ALL; padrao: TIME)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=10,
        help="Numero de mensagens a receber antes de sair (0 = infinito, padrao: 10)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=0,
        help="Timeout de espera por mensagem em ms (0 = sem timeout, padrao: 0)",
    )
    args = parser.parse_args()

    endpoints = args.endpoints if args.endpoints else [f"tcp://{args.host}:{args.port}"]
    run_subscriber(endpoints, args.topics, args.count, args.timeout)


if __name__ == "__main__":
    main()
