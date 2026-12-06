from __future__ import annotations

import argparse
import json
import socket
import time
from collections import Counter
from datetime import datetime, timezone

import zmq

from constCS import BIND_HOST, PORT1, PORT2


SUPPORTED_COMMANDS = {
    "ECHO <texto>": "Retorna o texto concatenado com '*' (comportamento original da Fig. 4.21)",
    "UPPER <texto>": "Converte o texto para letras maiusculas",
    "REVERSE <texto>": "Inverte os caracteres do texto",
    "COUNT <texto>": "Conta caracteres e palavras do texto",
    "CALC <add|sub|mul|div|pow> <a> <b>": "Executa operacao aritmetica remota",
    "PING": "Verifica conectividade e permite medir RTT no cliente",
    "STATS": "Retorna estatisticas do servidor (requisicoes, operacoes, uptime, host)",
    "HELP": "Lista os comandos disponiveis",
    "STOP": "Encerra o servidor graciosamente",
}


def compute_calc(op: str, a: float, b: float) -> float:
    op = op.lower()
    if op == "add":
        return a + b
    if op == "sub":
        return a - b
    if op == "mul":
        return a * b
    if op == "div":
        if b == 0:
            raise ZeroDivisionError("Divisao por zero nao e permitida.")
        return a / b
    if op == "pow":
        return a**b
    raise ValueError(f"Operacao aritmetica desconhecida: '{op}'. Use add, sub, mul, div ou pow.")


def parse_request(raw: str) -> tuple[str, dict]:
    """Aceita JSON estruturado ou comando textual simples."""
    text = raw.strip()
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict) and "op" in data:
                return str(data["op"]).upper(), data
        except json.JSONDecodeError:
            pass

    parts = text.split(maxsplit=1)
    if not parts:
        return "ECHO", {"text": ""}

    cmd = parts[0].upper()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd in {"ECHO", "UPPER", "REVERSE", "COUNT"}:
        return cmd, {"text": arg}
    if cmd == "CALC":
        tokens = arg.split()
        return "CALC", {"args": tokens}
    if cmd in {"PING", "STATS", "HELP", "STOP"}:
        return cmd, {}

    # Compatibilidade com o exemplo original: qualquer texto livre recebe '*'
    return "ECHO", {"text": text}


def run_server(bind_host: str, port1: str, port2: str) -> None:
    context = zmq.Context()
    sock = context.socket(zmq.REP)
    sock.setsockopt(zmq.LINGER, 0)

    endpoint1 = f"tcp://{bind_host}:{port1}"
    endpoint2 = f"tcp://{bind_host}:{port2}"
    sock.bind(endpoint1)
    sock.bind(endpoint2)

    hostname = socket.gethostname()
    started_at = time.time()
    total_requests = 0
    op_counts: Counter[str] = Counter()

    print(f"[REQ/REP Server] Host: {hostname}")
    print(f"[REQ/REP Server] Escutando em {endpoint1} e {endpoint2}")
    print("[REQ/REP Server] Aguardando requisicoes (envie STOP ou pressione Ctrl+C para sair)...")

    try:
        while True:
            raw_msg = sock.recv().decode("utf-8", errors="replace")
            total_requests += 1
            op, payload = parse_request(raw_msg)
            op_counts[op] += 1
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

            should_stop = False
            response: dict = {
                "ok": True,
                "op": op,
                "server_host": hostname,
                "timestamp": now_iso,
            }

            try:
                if op == "ECHO":
                    text = str(payload.get("text", ""))
                    response["result"] = f"{text}*"
                elif op == "UPPER":
                    text = str(payload.get("text", ""))
                    response["result"] = text.upper()
                elif op == "REVERSE":
                    text = str(payload.get("text", ""))
                    response["result"] = text[::-1]
                elif op == "COUNT":
                    text = str(payload.get("text", ""))
                    response["result"] = {
                        "characters": len(text),
                        "characters_no_spaces": len(text.replace(" ", "")),
                        "words": len(text.split()),
                    }
                elif op == "CALC":
                    if "calc_op" in payload:
                        calc_op = str(payload["calc_op"])
                        a = float(payload["a"])
                        b = float(payload["b"])
                    else:
                        tokens = payload.get("args", [])
                        if len(tokens) != 3:
                            raise ValueError("Uso: CALC <add|sub|mul|div|pow> <a> <b>")
                        calc_op, a, b = tokens[0], float(tokens[1]), float(tokens[2])
                    response["result"] = compute_calc(calc_op, a, b)
                elif op == "PING":
                    response["result"] = "PONG"
                elif op == "STATS":
                    response["result"] = {
                        "server_host": hostname,
                        "endpoints": [endpoint1, endpoint2],
                        "uptime_seconds": round(time.time() - started_at, 2),
                        "total_requests": total_requests,
                        "requests_by_op": dict(op_counts),
                    }
                elif op == "HELP":
                    response["result"] = SUPPORTED_COMMANDS
                elif op == "STOP":
                    response["result"] = "Servidor encerrando graciosamente."
                    should_stop = True
                else:
                    response["ok"] = False
                    response["error"] = f"Operacao nao suportada: {op}"
            except Exception as exc:
                response["ok"] = False
                response["error"] = str(exc)

            print(f"[{now_iso}] #{total_requests} op={op} ok={response['ok']} raw={raw_msg!r}")
            sock.send_string(json.dumps(response, ensure_ascii=False))

            if should_stop:
                print("[REQ/REP Server] Comando STOP recebido. Encerrando...")
                break
    except KeyboardInterrupt:
        print("\n[REQ/REP Server] Interrompido pelo usuario (Ctrl+C).")
    finally:
        sock.close()
        context.term()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Servidor ZeroMQ Request-Reply (baseado na Fig. 4.21)."
    )
    parser.add_argument("--bind", default=BIND_HOST, help=f"Endereco de bind (padrao: {BIND_HOST})")
    parser.add_argument("--port1", default=PORT1, help=f"Primeira porta (padrao: {PORT1})")
    parser.add_argument("--port2", default=PORT2, help=f"Segunda porta (padrao: {PORT2})")
    args = parser.parse_args()
    run_server(args.bind, args.port1, args.port2)


if __name__ == "__main__":
    main()
