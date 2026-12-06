from __future__ import annotations

import argparse
import json
import sys
import time

import zmq

from constCS import HOST, PORT1, TIMEOUT_MS


def send_request(sock: zmq.Socket, message: str) -> tuple[dict, float]:
    t0 = time.perf_counter()
    sock.send_string(message)
    reply_raw = sock.recv_string()
    rtt_ms = (time.perf_counter() - t0) * 1000.0
    return json.loads(reply_raw), rtt_ms


def format_reply(reply: dict, rtt_ms: float) -> str:
    host = reply.get("server_host", "?")
    op = reply.get("op", "?")
    if reply.get("ok"):
        result = reply.get("result")
        if isinstance(result, (dict, list)):
            pretty = json.dumps(result, indent=2, ensure_ascii=False)
            return f"[{host} | {op} | {rtt_ms:.2f} ms]\n{pretty}"
        return f"[{host} | {op} | {rtt_ms:.2f} ms] {result}"
    return f"[{host} | {op} | {rtt_ms:.2f} ms] ERRO: {reply.get('error')}"


def run_demo(sock: zmq.Socket) -> None:
    commands = [
        "PING",
        "Hello world 1",
        "UPPER sistemas distribuidos com zeromq",
        "REVERSE ZeroMQ",
        "COUNT Paradigmas de interacao em sistemas distribuidos",
        "CALC add 15.5 24.5",
        "CALC mul 7 6",
        "CALC div 10 0",
        "STATS",
    ]
    print("Executando bateria de demonstracao das operacoes REQ/REP:\n")
    for cmd in commands:
        print(f">>> {cmd}")
        reply, rtt_ms = send_request(sock, cmd)
        print(format_reply(reply, rtt_ms))
        print()


def run_interactive(sock: zmq.Socket) -> None:
    print("Modo interativo REQ/REP. Digite HELP para ver comandos ou 'quit' para sair.")
    while True:
        try:
            line = input("zmq-req> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line.lower() in {"quit", "exit"}:
            break
        reply, rtt_ms = send_request(sock, line)
        print(format_reply(reply, rtt_ms))
        if line.upper() == "STOP":
            break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cliente ZeroMQ Request-Reply (baseado na Fig. 4.21)."
    )
    parser.add_argument("--host", default=HOST, help=f"IP/host do servidor (padrao: {HOST})")
    parser.add_argument("--port", default=PORT1, help=f"Porta do servidor (padrao: {PORT1})")
    parser.add_argument(
        "--timeout",
        type=int,
        default=TIMEOUT_MS,
        help=f"Timeout em ms para resposta (padrao: {TIMEOUT_MS})",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Executa demonstracao automatizada de todas as operacoes",
    )
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Envia comando STOP para encerrar o servidor",
    )
    parser.add_argument(
        "command",
        nargs="*",
        help="Comando unico opcional (ex: CALC mul 6 7, UPPER ola, STATS)",
    )
    args = parser.parse_args()

    context = zmq.Context()
    sock = context.socket(zmq.REQ)
    sock.setsockopt(zmq.LINGER, 0)
    sock.setsockopt(zmq.RCVTIMEO, args.timeout)
    sock.setsockopt(zmq.SNDTIMEO, args.timeout)

    endpoint = f"tcp://{args.host}:{args.port}"
    print(f"[REQ Client] Conectando a {endpoint} (timeout={args.timeout}ms)...")
    sock.connect(endpoint)

    try:
        if args.demo:
            run_demo(sock)
        elif args.stop:
            reply, rtt_ms = send_request(sock, "STOP")
            print(format_reply(reply, rtt_ms))
        elif args.command:
            cmd = " ".join(args.command)
            reply, rtt_ms = send_request(sock, cmd)
            print(format_reply(reply, rtt_ms))
        else:
            run_interactive(sock)
    except zmq.Again:
        print(
            f"[REQ Client] Timeout ({args.timeout} ms) aguardando resposta de {endpoint}. "
            "Verifique se o servidor esta ativo e se a porta esta liberada no firewall/Security Group.",
            file=sys.stderr,
        )
        sys.exit(1)
    finally:
        sock.close()
        context.term()


if __name__ == "__main__":
    main()
