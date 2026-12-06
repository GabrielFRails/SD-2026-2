"""Servico de Aplicacao 1 em gRPC: Conversor de Unidades (ASR11).

Ao iniciar, registra seu endereco no Servico de Nomes via Bind (ou Rebind).
Ao encerrar, remove o registro automaticamente via Unbind.
"""

from __future__ import annotations

import argparse
from concurrent import futures
import logging
import signal
import socket
import threading

import const

const.ensure_generated_on_path()

import grpc
import UnitConverterService_pb2
import UnitConverterService_pb2_grpc

LOGGER = logging.getLogger("unit_converter_server")

# Fatores multiplicativos para conversao para a unidade base de cada categoria
LINEAR_CATEGORIES: dict[str, dict[str, float]] = {
    "length": {
        "mm": 0.001,
        "cm": 0.01,
        "m": 1.0,
        "km": 1000.0,
        "in": 0.0254,
        "ft": 0.3048,
        "yd": 0.9144,
        "mi": 1609.344,
    },
    "mass": {
        "mg": 1e-6,
        "g": 0.001,
        "kg": 1.0,
        "t": 1000.0,
        "oz": 0.028349523125,
        "lb": 0.45359237,
    },
    "data": {
        "B": 1.0,
        "KB": 1024.0,
        "MB": 1024.0**2,
        "GB": 1024.0**3,
        "TB": 1024.0**4,
    },
    "time": {
        "ms": 0.001,
        "s": 1.0,
        "min": 60.0,
        "h": 3600.0,
        "d": 86400.0,
    },
    "speed": {
        "m/s": 1.0,
        "km/h": 1.0 / 3.6,
        "mph": 0.44704,
        "kn": 1852.0 / 3600.0,
    },
}

TEMPERATURE_UNITS = ("C", "F", "K")

# Mapeamento case-insensitive e sinonimos comuns para nome canonico da unidade
UNIT_ALIASES: dict[str, tuple[str, str]] = {
    "c": ("temperature", "C"),
    "celsius": ("temperature", "C"),
    "f": ("temperature", "F"),
    "fahrenheit": ("temperature", "F"),
    "k": ("temperature", "K"),
    "kelvin": ("temperature", "K"),
}
for _cat, _units in LINEAR_CATEGORIES.items():
    for _canonical in _units:
        UNIT_ALIASES[_canonical.lower()] = (_cat, _canonical)


def _normalize_unit(raw_unit: str) -> tuple[str, str]:
    key = raw_unit.strip().lower()
    if key not in UNIT_ALIASES:
        raise ValueError(f"Unidade nao suportada: '{raw_unit}'.")
    return UNIT_ALIASES[key]


def convert_value(value: float, from_unit_raw: str, to_unit_raw: str) -> tuple[float, str, str, str]:
    """Executa a conversao e retorna (resultado, from_canon, to_canon, categoria)."""
    from_cat, from_unit = _normalize_unit(from_unit_raw)
    to_cat, to_unit = _normalize_unit(to_unit_raw)

    if from_cat != to_cat:
        raise ValueError(
            f"Conversao incompativel: '{from_unit}' ({from_cat}) -> '{to_unit}' ({to_cat})."
        )

    if from_cat == "temperature":
        # Converte para Celsius
        if from_unit == "C":
            celsius = value
        elif from_unit == "F":
            celsius = (value - 32.0) * 5.0 / 9.0
        else:  # K
            celsius = value - 273.15

        if celsius < -273.15 - 1e-9:
            raise ValueError(
                f"Temperatura abaixo do zero absoluto: {value} {from_unit}."
            )

        if to_unit == "C":
            converted = celsius
        elif to_unit == "F":
            converted = (celsius * 9.0 / 5.0) + 32.0
        else:  # K
            converted = celsius + 273.15

        return converted, from_unit, to_unit, from_cat

    factors = LINEAR_CATEGORIES[from_cat]
    base_value = value * factors[from_unit]
    converted = base_value / factors[to_unit]
    return converted, from_unit, to_unit, from_cat


class UnitConverterServicer(UnitConverterService_pb2_grpc.UnitConverterServiceServicer):
    """Implementacao gRPC do servico de conversao de unidades."""

    def __init__(self, served_by: str) -> None:
        self._served_by = served_by

    def _convert_item(self, request, context):
        try:
            converted, from_u, to_u, category = convert_value(
                request.value, request.from_unit, request.to_unit
            )
        except ValueError as exc:
            LOGGER.warning("Conversao invalida: %s", exc)
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))

        formatted = f"{request.value:g} {from_u} = {converted:.6g} {to_u}"
        LOGGER.info("Convert [%s]: %s", category, formatted)
        return UnitConverterService_pb2.ConvertResponse(
            original_value=request.value,
            converted_value=converted,
            from_unit=from_u,
            to_unit=to_u,
            category=category,
            formatted=formatted,
            served_by=self._served_by,
        )

    def Convert(self, request, context):
        return self._convert_item(request, context)

    def ConvertBatch(self, request, context):
        if not request.items:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "A requisicao em lote nao possui itens.",
            )
        results = [self._convert_item(item, context) for item in request.items]
        return UnitConverterService_pb2.BatchConvertResponse(
            results=results,
            served_by=self._served_by,
        )

    def GetSupportedUnits(self, request, context):
        categories = [
            UnitConverterService_pb2.UnitCategory(
                category="temperature",
                units=list(TEMPERATURE_UNITS),
            )
        ]
        for cat, units in LINEAR_CATEGORIES.items():
            categories.append(
                UnitConverterService_pb2.UnitCategory(
                    category=cat,
                    units=list(units.keys()),
                )
            )
        LOGGER.info("GetSupportedUnits atendido (%d categorias)", len(categories))
        return UnitConverterService_pb2.SupportedUnitsResponse(
            categories=categories,
            served_by=self._served_by,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Servico gRPC Conversor de Unidades com registro no Servico de Nomes."
    )
    parser.add_argument(
        "--name",
        default=const.UNIT_CONVERTER_SERVICE_NAME,
        help=f"Nome logico no Servico de Nomes (padrao: {const.UNIT_CONVERTER_SERVICE_NAME}).",
    )
    parser.add_argument(
        "--bind",
        default=const.UNIT_CONVERTER_BIND,
        help=f"Endereco local de bind (padrao: {const.UNIT_CONVERTER_BIND}).",
    )
    parser.add_argument(
        "--port",
        default=const.UNIT_CONVERTER_PORT,
        help=f"Porta TCP do servico (padrao: {const.UNIT_CONVERTER_PORT}).",
    )
    parser.add_argument(
        "--advertise-host",
        default=None,
        help="IP/host anunciado no Servico de Nomes (ex.: IP da instancia AWS).",
    )
    parser.add_argument(
        "--ns-host",
        default=const.NS_IPADDR,
        help=f"Host do Servico de Nomes (padrao: {const.NS_IPADDR}).",
    )
    parser.add_argument(
        "--ns-port",
        default=const.NS_PORT,
        help=f"Porta do Servico de Nomes (padrao: {const.NS_PORT}).",
    )
    parser.add_argument(
        "--no-rebind",
        action="store_true",
        help="Nao tenta Rebind caso o nome ja esteja registrado no Servico de Nomes.",
    )
    return parser.parse_args()


def serve() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    advertise_host = const.resolve_advertise_host(args.ns_host, args.advertise_host)
    served_by = f"{socket.gethostname()} ({advertise_host}:{args.port})"

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    UnitConverterService_pb2_grpc.add_UnitConverterServiceServicer_to_server(
        UnitConverterServicer(served_by=served_by),
        server,
    )
    bound_port = server.add_insecure_port(f"{args.bind}:{args.port}")
    if bound_port == 0:
        raise RuntimeError(f"Nao foi possivel abrir porta {args.bind}:{args.port}")

    server.start()
    LOGGER.info(
        "UnitConverterService escutando em %s:%s (anunciando %s:%s)",
        args.bind,
        args.port,
        advertise_host,
        args.port,
    )

    try:
        op = const.register_service(
            ns_host=args.ns_host,
            ns_port=args.ns_port,
            service_name=args.name,
            advertise_host=advertise_host,
            service_port=args.port,
            allow_rebind=not args.no_rebind,
        )
        LOGGER.info(
            "Registrado no Servico de Nomes (%s:%s) via %s: '%s' -> %s:%s",
            args.ns_host,
            args.ns_port,
            op,
            args.name,
            advertise_host,
            args.port,
        )
    except Exception:
        LOGGER.exception("Falha ao registrar servico no Servico de Nomes.")
        server.stop(grace=1).wait()
        raise

    stop_event = threading.Event()

    def _handle_signal(signum, _frame):
        LOGGER.info("Sinal %s recebido; encerrando UnitConverterService...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    stop_event.wait()

    try:
        status = const.unregister_service(args.ns_host, args.ns_port, args.name)
        LOGGER.info("Unbind no Servico de Nomes para '%s': %s", args.name, status)
    except Exception as exc:
        LOGGER.warning("Nao foi possivel executar Unbind no encerramento: %s", exc)

    server.stop(grace=2).wait()
    LOGGER.info("UnitConverterService encerrado.")


if __name__ == "__main__":
    serve()
