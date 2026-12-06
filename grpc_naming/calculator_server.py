"""Servico de Aplicacao 2 em gRPC: Calculadora e Estatistica (ASR11).

Ao iniciar, registra seu endereco no Servico de Nomes via Bind (ou Rebind).
Ao encerrar, remove o registro automaticamente via Unbind.
"""

from __future__ import annotations

import argparse
from concurrent import futures
import logging
import math
import signal
import socket
import statistics
import threading

import const

const.ensure_generated_on_path()

import grpc
import CalculatorService_pb2
import CalculatorService_pb2_grpc

LOGGER = logging.getLogger("calculator_server")


class CalculatorServicer(CalculatorService_pb2_grpc.CalculatorServiceServicer):
    """Implementacao gRPC do servico de calculadora e estatistica descritiva."""

    def __init__(self, served_by: str) -> None:
        self._served_by = served_by

    def Calculate(self, request, context):
        op = request.operation.strip().lower()
        a = request.a
        b = request.b

        if op in {"add", "+"}:
            result = a + b
            expr = f"{a:g} + {b:g} = {result:g}"
            canonical = "add"
        elif op in {"sub", "-"}:
            result = a - b
            expr = f"{a:g} - {b:g} = {result:g}"
            canonical = "sub"
        elif op in {"mul", "*"}:
            result = a * b
            expr = f"{a:g} * {b:g} = {result:g}"
            canonical = "mul"
        elif op in {"div", "/"}:
            if b == 0:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "Divisao por zero nao permitida.",
                )
            result = a / b
            expr = f"{a:g} / {b:g} = {result:g}"
            canonical = "div"
        elif op in {"mod", "%"}:
            if b == 0:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "Modulo por zero nao permitido.",
                )
            result = a % b
            expr = f"{a:g} % {b:g} = {result:g}"
            canonical = "mod"
        elif op in {"pow", "**", "^"}:
            try:
                result = math.pow(a, b)
            except (ValueError, OverflowError) as exc:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    f"Erro na potenciacao ({a} ** {b}): {exc}",
                )
            expr = f"{a:g} ^ {b:g} = {result:g}"
            canonical = "pow"
        elif op == "sqrt":
            if a < 0:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "Raiz quadrada de numero negativo nao suportada.",
                )
            result = math.sqrt(a)
            expr = f"sqrt({a:g}) = {result:g}"
            canonical = "sqrt"
        else:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                f"Operacao nao suportada: '{request.operation}'. "
                "Use: add, sub, mul, div, mod, pow, sqrt.",
            )

        LOGGER.info("Calculate: %s", expr)
        return CalculatorService_pb2.CalcResponse(
            operation=canonical,
            a=a,
            b=b,
            result=result,
            expression=expr,
            served_by=self._served_by,
        )

    def Statistics(self, request, context):
        values = list(request.values)
        if not values:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Informe ao menos um valor numerico para estatistica.",
            )

        total = sum(values)
        mean = statistics.fmean(values)
        median = statistics.median(values)
        min_val = min(values)
        max_val = max(values)
        std_dev = statistics.pstdev(values) if len(values) > 1 else 0.0

        LOGGER.info(
            "Statistics (%d valores): mean=%.4g median=%.4g std=%.4g",
            len(values),
            mean,
            median,
            std_dev,
        )
        return CalculatorService_pb2.StatsResponse(
            count=len(values),
            sum=total,
            mean=mean,
            median=median,
            min=min_val,
            max=max_val,
            std_dev=std_dev,
            served_by=self._served_by,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Servico gRPC Calculadora/Estatistica com registro no Servico de Nomes."
    )
    parser.add_argument(
        "--name",
        default=const.CALCULATOR_SERVICE_NAME,
        help=f"Nome logico no Servico de Nomes (padrao: {const.CALCULATOR_SERVICE_NAME}).",
    )
    parser.add_argument(
        "--bind",
        default=const.CALCULATOR_BIND,
        help=f"Endereco local de bind (padrao: {const.CALCULATOR_BIND}).",
    )
    parser.add_argument(
        "--port",
        default=const.CALCULATOR_PORT,
        help=f"Porta TCP do servico (padrao: {const.CALCULATOR_PORT}).",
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
    CalculatorService_pb2_grpc.add_CalculatorServiceServicer_to_server(
        CalculatorServicer(served_by=served_by),
        server,
    )
    bound_port = server.add_insecure_port(f"{args.bind}:{args.port}")
    if bound_port == 0:
        raise RuntimeError(f"Nao foi possivel abrir porta {args.bind}:{args.port}")

    server.start()
    LOGGER.info(
        "CalculatorService escutando em %s:%s (anunciando %s:%s)",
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
        LOGGER.info("Sinal %s recebido; encerrando CalculatorService...", signum)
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
    LOGGER.info("CalculatorService encerrado.")


if __name__ == "__main__":
    serve()
