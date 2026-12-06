import argparse
import json
import sys
import time

import zmq

from constCS import HOST, PORT1, TIMEOUT_MS


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cliente 1 ZeroMQ Request-Reply (conecta na PORT1)."
    )
    parser.add_argument("--host", default=HOST, help=f"IP/host do servidor (padrao: {HOST})")
    parser.add_argument("--port", default=PORT1, help=f"Porta do servidor (padrao: {PORT1})")
    parser.add_argument("--timeout", type=int, default=TIMEOUT_MS, help="Timeout em ms")
    args = parser.parse_args()

    context = zmq.Context()
    sock = context.socket(zmq.REQ)
    sock.setsockopt(zmq.LINGER, 0)
    sock.setsockopt(zmq.RCVTIMEO, args.timeout)

    endpoint = f"tcp://{args.host}:{args.port}"
    sock.connect(endpoint)

    messages = [
        "Hello world 1",
        "UPPER cliente 1 conectado na porta 1",
        "CALC add 10 32",
    ]

    try:
        for msg in messages:
            t0 = time.perf_counter()
            sock.send_string(msg)
            reply = json.loads(sock.recv_string())
            rtt_ms = (time.perf_counter() - t0) * 1000.0
            print(
                f"[Client 1 -> {endpoint}] {msg!r} => {reply.get('result')!r} "
                f"(host={reply.get('server_host')}, rtt={rtt_ms:.2f} ms)"
            )
    except zmq.Again:
        print(f"[Client 1] Timeout aguardando resposta de {endpoint}.", file=sys.stderr)
        sys.exit(1)
    finally:
        sock.close()
        context.term()


if __name__ == "__main__":
    main()
