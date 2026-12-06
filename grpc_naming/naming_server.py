"""Servico de Nomes em gRPC (ASR11).

Fornece as quatro operacoes exigidas:
- Bind: registra nome e endereco (ip, porta) de um servidor
- Lookup: consulta o endereco registrado para um nome
- Rebind: atualiza o endereco de um nome ja registrado
- Unbind: remove o registro de um nome
"""

from __future__ import annotations

import argparse
from concurrent import futures
import logging
import signal
import threading

import const

const.ensure_generated_on_path()

import grpc
import SimpleNamingService_pb2
import SimpleNamingService_pb2_grpc

LOGGER = logging.getLogger("naming_server")


class SimpleNamingServer(SimpleNamingService_pb2_grpc.SimpleNamingServiceServicer):
    """Implementacao thread-safe em memoria do SimpleNamingService."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._registry: dict[str, tuple[str, str]] = {}

    def Bind(self, request, context):
        name = request.name.strip()
        ip = request.address.ipaddress.strip()
        port = request.address.portnumber.strip()

        if not name or not ip or not port:
            LOGGER.warning(
                "Bind rejeitado (campos vazios): name=%r ip=%r port=%r",
                name,
                ip,
                port,
            )
            return SimpleNamingService_pb2.StatusMsg(status="NOK")

        with self._lock:
            if name in self._registry:
                existing = self._registry[name]
                LOGGER.warning(
                    "Bind rejeitado: '%s' ja registrado em %s:%s (use Rebind para atualizar)",
                    name,
                    existing[0],
                    existing[1],
                )
                return SimpleNamingService_pb2.StatusMsg(status="NOK")

            self._registry[name] = (ip, port)
            LOGGER.info("Bind OK: '%s' -> %s:%s", name, ip, port)
            return SimpleNamingService_pb2.StatusMsg(status="OK")

    def Lookup(self, request, context):
        name = request.name.strip()
        with self._lock:
            entry = self._registry.get(name)

        if entry is None:
            LOGGER.info("Lookup MISS: '%s' nao encontrado", name)
            return SimpleNamingService_pb2.AddressMsg(ipaddress="", portnumber="")

        LOGGER.info("Lookup HIT: '%s' -> %s:%s", name, entry[0], entry[1])
        return SimpleNamingService_pb2.AddressMsg(
            ipaddress=entry[0],
            portnumber=entry[1],
        )

    def Rebind(self, request, context):
        name = request.name.strip()
        ip = request.address.ipaddress.strip()
        port = request.address.portnumber.strip()

        if not name or not ip or not port:
            LOGGER.warning(
                "Rebind rejeitado (campos vazios): name=%r ip=%r port=%r",
                name,
                ip,
                port,
            )
            return SimpleNamingService_pb2.StatusMsg(status="NOK")

        with self._lock:
            if name not in self._registry:
                LOGGER.warning(
                    "Rebind rejeitado: '%s' nao esta registrado (use Bind primeiro)",
                    name,
                )
                return SimpleNamingService_pb2.StatusMsg(status="NOK")

            previous = self._registry[name]
            self._registry[name] = (ip, port)
            LOGGER.info(
                "Rebind OK: '%s' atualizado de %s:%s para %s:%s",
                name,
                previous[0],
                previous[1],
                ip,
                port,
            )
            return SimpleNamingService_pb2.StatusMsg(status="OK")

    def Unbind(self, request, context):
        name = request.name.strip()
        with self._lock:
            removed = self._registry.pop(name, None)

        if removed is None:
            LOGGER.warning("Unbind rejeitado: '%s' nao encontrado", name)
            return SimpleNamingService_pb2.StatusMsg(status="NOK")

        LOGGER.info(
            "Unbind OK: '%s' (%s:%s) removido",
            name,
            removed[0],
            removed[1],
        )
        return SimpleNamingService_pb2.StatusMsg(status="OK")


def create_server(bind_addr: str, port: str, max_workers: int = 10) -> grpc.Server:
    """Cria e vincula a instancia do servidor gRPC de nomes."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=max_workers))
    SimpleNamingService_pb2_grpc.add_SimpleNamingServiceServicer_to_server(
        SimpleNamingServer(),
        server,
    )
    bound_port = server.add_insecure_port(f"{bind_addr}:{port}")
    if bound_port == 0:
        raise RuntimeError(f"Nao foi possivel abrir porta {bind_addr}:{port}")
    return server


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Servidor do Servico de Nomes em gRPC (Bind/Lookup/Rebind/Unbind)."
    )
    parser.add_argument(
        "--bind",
        default=const.NS_BIND_ADDR,
        help=f"Endereco local de bind (padrao: {const.NS_BIND_ADDR}).",
    )
    parser.add_argument(
        "--port",
        default=const.NS_PORT,
        help=f"Porta TCP do Servico de Nomes (padrao: {const.NS_PORT}).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=10,
        help="Numero maximo de threads no pool gRPC (padrao: 10).",
    )
    return parser.parse_args()


def serve() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    server = create_server(args.bind, args.port, args.workers)
    server.start()
    LOGGER.info("Servico de Nomes escutando em %s:%s", args.bind, args.port)

    stop_event = threading.Event()

    def _handle_signal(signum, _frame):
        LOGGER.info("Sinal %s recebido; encerrando Servico de Nomes...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    stop_event.wait()
    server.stop(grace=2).wait()
    LOGGER.info("Servico de Nomes encerrado.")


if __name__ == "__main__":
    serve()
