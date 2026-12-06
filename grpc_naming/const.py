"""Constantes e utilitarios compartilhados para os servicos gRPC (ASR11)."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
GENERATED_DIR = BASE_DIR / "generated"


def ensure_generated_on_path() -> None:
    """Garante que o diretorio de stubs gerados esteja em sys.path."""
    gen_str = str(GENERATED_DIR)
    if gen_str not in sys.path:
        sys.path.insert(0, gen_str)


# Configuracoes do Servico de Nomes (compativel com const.py do professor)
NS_BIND_ADDR = os.getenv("GRPC_NS_BIND", "[::]")
NS_IPADDR = os.getenv("GRPC_NS_HOST", "127.0.0.1")
NS_PORT = os.getenv("GRPC_NS_PORT", "5678")

# Nomes logicos e portas padrao dos dois servicos de aplicacao
UNIT_CONVERTER_SERVICE_NAME = os.getenv(
    "GRPC_UNIT_CONVERTER_NAME", "UnitConverterService"
)
UNIT_CONVERTER_BIND = os.getenv("GRPC_UNIT_CONVERTER_BIND", "[::]")
UNIT_CONVERTER_PORT = os.getenv("GRPC_UNIT_CONVERTER_PORT", "50051")

CALCULATOR_SERVICE_NAME = os.getenv(
    "GRPC_CALCULATOR_NAME", "CalculatorService"
)
CALCULATOR_BIND = os.getenv("GRPC_CALCULATOR_BIND", "[::]")
CALCULATOR_PORT = os.getenv("GRPC_CALCULATOR_PORT", "50052")

RPC_TIMEOUT = float(os.getenv("GRPC_RPC_TIMEOUT", "5.0"))
CHANNEL_OPTIONS = [("grpc.enable_http_proxy", 0)]


def create_channel(target: str):
    """Cria um canal gRPC direto (sem interferencia de variaveis HTTP_PROXY)."""
    ensure_generated_on_path()
    import grpc

    return grpc.insecure_channel(target, options=CHANNEL_OPTIONS)


def resolve_advertise_host(ns_host: str, explicit_host: str | None = None) -> str:
    """Determina o endereco IP que o servidor deve registrar no Servico de Nomes.

    Se `explicit_host` for informado (ex.: IP publico/privado EC2), usa-o.
    Caso contrario, se o Servico de Nomes estiver em loopback, usa `127.0.0.1`.
    Se o Servico de Nomes for remoto, detecta automaticamente o IP local de saida
    na interface que alcanca `ns_host`.
    """
    if explicit_host:
        return explicit_host

    if ns_host in {"127.0.0.1", "localhost", "::1"}:
        return "127.0.0.1"

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((ns_host, 80))
        return sock.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())
    finally:
        sock.close()


def register_service(
    ns_host: str,
    ns_port: str,
    service_name: str,
    advertise_host: str,
    service_port: str,
    allow_rebind: bool = True,
    timeout: float = RPC_TIMEOUT,
) -> str:
    """Registra um servico no Servico de Nomes via Bind (com fallback para Rebind)."""
    ensure_generated_on_path()
    import grpc
    import SimpleNamingService_pb2
    import SimpleNamingService_pb2_grpc

    address = SimpleNamingService_pb2.AddressMsg(
        ipaddress=advertise_host,
        portnumber=str(service_port),
    )
    bind_msg = SimpleNamingService_pb2.BindMsg(name=service_name, address=address)

    with create_channel(f"{ns_host}:{ns_port}") as channel:
        stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
        resp = stub.Bind(bind_msg, timeout=timeout)
        if resp.status == "OK":
            return "BIND"
        if allow_rebind:
            rebind_resp = stub.Rebind(bind_msg, timeout=timeout)
            if rebind_resp.status == "OK":
                return "REBIND"
            raise RuntimeError(
                f"Falha ao executar Rebind para '{service_name}': status={rebind_resp.status}"
            )
        raise RuntimeError(
            f"Falha ao executar Bind para '{service_name}': status={resp.status}"
        )


def unregister_service(
    ns_host: str,
    ns_port: str,
    service_name: str,
    timeout: float = RPC_TIMEOUT,
) -> str:
    """Remove o registro de um servico no Servico de Nomes via Unbind."""
    ensure_generated_on_path()
    import grpc
    import SimpleNamingService_pb2
    import SimpleNamingService_pb2_grpc

    with create_channel(f"{ns_host}:{ns_port}") as channel:
        stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
        resp = stub.Unbind(
            SimpleNamingService_pb2.NameMsg(name=service_name), timeout=timeout
        )
        return resp.status
