from __future__ import annotations

import argparse
import json
import os
import platform
import random
import socket
import time
from collections import Counter
from datetime import datetime, timezone

import zmq

from constPS import ALL_TOPICS, BIND_HOST, DEFAULT_INTERVAL, PORT


def collect_system_metrics() -> dict:
    """Coleta metricas reais do host usando apenas a biblioteca padrao do Python."""
    metrics: dict = {
        "os": platform.system(),
        "cpu_count": os.cpu_count(),
    }
    try:
        load1, load5, load15 = os.getloadavg()
        metrics["load_avg"] = {
            "1m": round(load1, 2),
            "5m": round(load5, 2),
            "15m": round(load15, 2),
        }
    except OSError:
        metrics["load_avg"] = None

    # Disponivel em Linux (ex.: instancias AWS EC2 Ubuntu / Amazon Linux)
    if os.path.exists("/proc/meminfo"):
        meminfo: dict[str, int] = {}
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                for line in fh:
                    parts = line.split()
                    if len(parts) >= 2 and parts[0].rstrip(":") in {"MemTotal", "MemAvailable"}:
                        meminfo[parts[0].rstrip(":")] = int(parts[1])
            if "MemTotal" in meminfo and "MemAvailable" in meminfo:
                total_mb = round(meminfo["MemTotal"] / 1024, 1)
                avail_mb = round(meminfo["MemAvailable"] / 1024, 1)
                used_pct = round((1.0 - avail_mb / total_mb) * 100.0, 1) if total_mb > 0 else 0.0
                metrics["memory"] = {
                    "total_mb": total_mb,
                    "available_mb": avail_mb,
                    "used_pct": used_pct,
                }
        except OSError:
            pass

    return metrics


def publish_message(
    sock: zmq.Socket,
    topic: str,
    seq: int,
    hostname: str,
    data: dict,
) -> None:
    payload = {
        "seq": seq,
        "topic": topic,
        "publisher_host": hostname,
        "sent_at": round(time.time(), 6),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": data,
    }
    wire = f"{topic} {json.dumps(payload, ensure_ascii=False)}"
    sock.send_string(wire)
    print(f"[PUB -> {topic} #{seq}] {json.dumps(data, ensure_ascii=False)}")


def run_publisher(
    bind_host: str,
    port: str,
    interval: float,
    topics: list[str],
    alert_temp: float,
    cycles: int,
) -> None:
    context = zmq.Context()
    sock = context.socket(zmq.PUB)
    sock.setsockopt(zmq.LINGER, 0)

    endpoint = f"tcp://{bind_host}:{port}"
    sock.bind(endpoint)

    hostname = socket.gethostname()
    seq_by_topic: Counter[str] = Counter()
    rooms = ["datacenter-a", "datacenter-b", "rack-01", "rack-02"]

    print(f"[PUB] Host: {hostname}")
    print(f"[PUB] Publicando em {endpoint} a cada {interval}s")
    print(f"[PUB] Topicos habilitados: {', '.join(topics)} (limiar ALERT: {alert_temp} C)")
    print("[PUB] Pressione Ctrl+C para encerrar.\n")

    cycle = 0
    try:
        while cycles == 0 or cycle < cycles:
            time.sleep(interval)
            cycle += 1

            if "TIME" in topics:
                seq_by_topic["TIME"] += 1
                publish_message(
                    sock,
                    "TIME",
                    seq_by_topic["TIME"],
                    hostname,
                    {"local_asctime": time.asctime()},
                )

            if "METRICS" in topics:
                seq_by_topic["METRICS"] += 1
                publish_message(
                    sock,
                    "METRICS",
                    seq_by_topic["METRICS"],
                    hostname,
                    collect_system_metrics(),
                )

            if "SENSOR" in topics or "ALERT" in topics:
                room = random.choice(rooms)
                temp_c = round(random.uniform(20.0, 34.0), 1)
                humidity_pct = round(random.uniform(35.0, 75.0), 1)

                if "SENSOR" in topics:
                    seq_by_topic["SENSOR"] += 1
                    publish_message(
                        sock,
                        "SENSOR",
                        seq_by_topic["SENSOR"],
                        hostname,
                        {
                            "room": room,
                            "temperature_c": temp_c,
                            "humidity_pct": humidity_pct,
                        },
                    )

                if "ALERT" in topics and temp_c >= alert_temp:
                    seq_by_topic["ALERT"] += 1
                    publish_message(
                        sock,
                        "ALERT",
                        seq_by_topic["ALERT"],
                        hostname,
                        {
                            "severity": "HIGH" if temp_c >= alert_temp + 3.0 else "WARNING",
                            "room": room,
                            "temperature_c": temp_c,
                            "threshold_c": alert_temp,
                            "message": f"Temperatura elevada em {room}: {temp_c} C",
                        },
                    )
    except KeyboardInterrupt:
        print("\n[PUB] Interrompido pelo usuario (Ctrl+C).")
    finally:
        sock.close()
        context.term()
        print(f"[PUB] Total publicado por topico: {dict(seq_by_topic)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publisher ZeroMQ multi-topico (baseado na Fig. 4.22)."
    )
    parser.add_argument("--bind", default=BIND_HOST, help=f"Endereco de bind (padrao: {BIND_HOST})")
    parser.add_argument("--port", default=PORT, help=f"Porta TCP (padrao: {PORT})")
    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL,
        help=f"Intervalo entre ciclos de publicacao em segundos (padrao: {DEFAULT_INTERVAL})",
    )
    parser.add_argument(
        "--topics",
        nargs="+",
        default=list(ALL_TOPICS),
        help=f"Topicos a publicar (padrao: {' '.join(ALL_TOPICS)})",
    )
    parser.add_argument(
        "--alert-temp",
        type=float,
        default=28.0,
        help="Temperatura em C que dispara eventos no topico ALERT (padrao: 28.0)",
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=0,
        help="Numero de ciclos antes de sair (0 = infinito, padrao: 0)",
    )
    args = parser.parse_args()
    topics = [t.upper() for t in args.topics]
    run_publisher(args.bind, args.port, args.interval, topics, args.alert_temp, args.cycles)


if __name__ == "__main__":
    main()
