"""Cliente gRPC com descoberta dinamica via Servico de Nomes (ASR11).

O cliente conhece apenas o endereco do Servico de Nomes e descobre
dinamicamente (via Lookup) o IP e porta dos dois servicos de aplicacao:
- UnitConverterService (Conversor de Unidades)
- CalculatorService (Calculadora e Estatistica)
"""

from __future__ import annotations

import argparse
import sys

import const

const.ensure_generated_on_path()

import grpc
import CalculatorService_pb2
import CalculatorService_pb2_grpc
import SimpleNamingService_pb2
import SimpleNamingService_pb2_grpc
import UnitConverterService_pb2
import UnitConverterService_pb2_grpc


class ServiceNotFoundError(RuntimeError):
    """Lancada quando o Servico de Nomes nao encontra o servico solicitado."""


class NamingDirectoryClient:
    """Cliente auxiliar para consultar e gerenciar o Servico de Nomes."""

    def __init__(
        self,
        ns_host: str = const.NS_IPADDR,
        ns_port: str = const.NS_PORT,
        timeout: float = const.RPC_TIMEOUT,
    ) -> None:
        self.ns_target = f"{ns_host}:{ns_port}"
        self.timeout = timeout

    def bind(self, name: str, ip: str, port: str) -> str:
        with const.create_channel(self.ns_target) as channel:
            stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
            resp = stub.Bind(
                SimpleNamingService_pb2.BindMsg(
                    name=name,
                    address=SimpleNamingService_pb2.AddressMsg(
                        ipaddress=ip, portnumber=str(port)
                    ),
                ),
                timeout=self.timeout,
            )
            return resp.status

    def rebind(self, name: str, ip: str, port: str) -> str:
        with const.create_channel(self.ns_target) as channel:
            stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
            resp = stub.Rebind(
                SimpleNamingService_pb2.BindMsg(
                    name=name,
                    address=SimpleNamingService_pb2.AddressMsg(
                        ipaddress=ip, portnumber=str(port)
                    ),
                ),
                timeout=self.timeout,
            )
            return resp.status

    def unbind(self, name: str) -> str:
        with const.create_channel(self.ns_target) as channel:
            stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
            resp = stub.Unbind(
                SimpleNamingService_pb2.NameMsg(name=name),
                timeout=self.timeout,
            )
            return resp.status

    def lookup(self, name: str) -> tuple[str, str]:
        with const.create_channel(self.ns_target) as channel:
            stub = SimpleNamingService_pb2_grpc.SimpleNamingServiceStub(channel)
            resp = stub.Lookup(
                SimpleNamingService_pb2.NameMsg(name=name),
                timeout=self.timeout,
            )
            return resp.ipaddress, resp.portnumber

    def resolve_target(self, name: str) -> str:
        ip, port = self.lookup(name)
        if not ip or not port:
            raise ServiceNotFoundError(
                f"Servico '{name}' nao encontrado no Servico de Nomes ({self.ns_target})."
            )
        return f"{ip}:{port}"


def call_convert(
    ns: NamingDirectoryClient,
    value: float,
    from_unit: str,
    to_unit: str,
    service_name: str = const.UNIT_CONVERTER_SERVICE_NAME,
):
    target = ns.resolve_target(service_name)
    with const.create_channel(target) as channel:
        stub = UnitConverterService_pb2_grpc.UnitConverterServiceStub(channel)
        return target, stub.Convert(
            UnitConverterService_pb2.ConvertRequest(
                value=value,
                from_unit=from_unit,
                to_unit=to_unit,
            ),
            timeout=ns.timeout,
        )


def call_convert_batch(
    ns: NamingDirectoryClient,
    items: list[tuple[float, str, str]],
    service_name: str = const.UNIT_CONVERTER_SERVICE_NAME,
):
    target = ns.resolve_target(service_name)
    req_items = [
        UnitConverterService_pb2.ConvertRequest(
            value=val, from_unit=src, to_unit=dst
        )
        for val, src, dst in items
    ]
    with const.create_channel(target) as channel:
        stub = UnitConverterService_pb2_grpc.UnitConverterServiceStub(channel)
        return target, stub.ConvertBatch(
            UnitConverterService_pb2.BatchConvertRequest(items=req_items),
            timeout=ns.timeout,
        )


def call_supported_units(
    ns: NamingDirectoryClient,
    service_name: str = const.UNIT_CONVERTER_SERVICE_NAME,
):
    target = ns.resolve_target(service_name)
    with const.create_channel(target) as channel:
        stub = UnitConverterService_pb2_grpc.UnitConverterServiceStub(channel)
        return target, stub.GetSupportedUnits(
            UnitConverterService_pb2.Empty(),
            timeout=ns.timeout,
        )


def call_calculate(
    ns: NamingDirectoryClient,
    operation: str,
    a: float,
    b: float = 0.0,
    service_name: str = const.CALCULATOR_SERVICE_NAME,
):
    target = ns.resolve_target(service_name)
    with const.create_channel(target) as channel:
        stub = CalculatorService_pb2_grpc.CalculatorServiceStub(channel)
        return target, stub.Calculate(
            CalculatorService_pb2.CalcRequest(operation=operation, a=a, b=b),
            timeout=ns.timeout,
        )


def call_statistics(
    ns: NamingDirectoryClient,
    values: list[float],
    service_name: str = const.CALCULATOR_SERVICE_NAME,
):
    target = ns.resolve_target(service_name)
    with const.create_channel(target) as channel:
        stub = CalculatorService_pb2_grpc.CalculatorServiceStub(channel)
        return target, stub.Statistics(
            CalculatorService_pb2.StatsRequest(values=values),
            timeout=ns.timeout,
        )


def run_demo(
    ns: NamingDirectoryClient,
    converter_name: str,
    calculator_name: str,
) -> None:
    print(f"=== Demonstracao ASR11 (Servico de Nomes: {ns.ns_target}) ===\n")

    # 1. Descoberta e chamadas ao Servico 1 (Conversor de Unidades)
    print(f"[1] Consultando '{converter_name}' no Servico de Nomes...")
    target, units_resp = call_supported_units(ns, converter_name)
    print(f"    Descoberto em: {target} | Servidor: {units_resp.served_by}")
    for cat in units_resp.categories:
        print(f"    - {cat.category}: {', '.join(cat.units)}")

    print("\n[2] Conversoes individuais no UnitConverterService:")
    samples = [
        (100.0, "C", "F"),
        (0.0, "C", "K"),
        (5.0, "km", "mi"),
        (70.0, "kg", "lb"),
        (2.5, "GB", "MB"),
        (90.0, "km/h", "m/s"),
    ]
    for val, src, dst in samples:
        _, resp = call_convert(ns, val, src, dst, converter_name)
        print(f"    {resp.formatted} [{resp.category}] (por {resp.served_by})")

    print("\n[3] Conversao em lote (ConvertBatch):")
    _, batch_resp = call_convert_batch(
        ns,
        [(32.0, "F", "C"), (180.0, "min", "h"), (1000.0, "m", "ft")],
        converter_name,
    )
    for item in batch_resp.results:
        print(f"    {item.formatted}")

    # 2. Descoberta e chamadas ao Servico 2 (Calculadora e Estatistica)
    print(f"\n[4] Consultando '{calculator_name}' no Servico de Nomes...")
    calc_target, add_resp = call_calculate(ns, "add", 15, 27, calculator_name)
    print(f"    Descoberto em: {calc_target} | Servidor: {add_resp.served_by}")
    print(f"    {add_resp.expression}")

    for op, a, b in [("mul", 6, 7), ("div", 22, 7), ("pow", 2, 10), ("sqrt", 144, 0)]:
        _, resp = call_calculate(ns, op, a, b, calculator_name)
        print(f"    {resp.expression}")

    print("\n[5] Estatistica descritiva (CalculatorService.Statistics):")
    dataset = [12.5, 18.0, 21.5, 25.0, 25.0, 31.0]
    _, stats_resp = call_statistics(ns, dataset, calculator_name)
    print(
        f"    Valores: {dataset}\n"
        f"    count={stats_resp.count}, sum={stats_resp.sum:.2f}, "
        f"mean={stats_resp.mean:.2f}, median={stats_resp.median:.2f}, "
        f"min={stats_resp.min:.2f}, max={stats_resp.max:.2f}, "
        f"std_dev={stats_resp.std_dev:.4f} (por {stats_resp.served_by})"
    )

    # 3. Validacao de erros e Lookup inexistente
    print("\n[6] Teste de tratamento de erros:")
    try:
        call_calculate(ns, "div", 10, 0, calculator_name)
    except grpc.RpcError as err:
        print(f"    Divisao por zero rejeitada corretamente ({err.code().name}): {err.details()}")

    ip, port = ns.lookup("ServicoInexistente")
    print(f"    Lookup('ServicoInexistente') -> ip='{ip}', port='{port}'")

    print("\n=== Demonstracao concluida com sucesso! ===")


def run_interactive(
    ns: NamingDirectoryClient,
    converter_name: str,
    calculator_name: str,
) -> None:
    print(f"Cliente gRPC Interativo (Servico de Nomes: {ns.ns_target})")
    while True:
        print(
            "\nEscolha uma opcao:\n"
            "  1 - Converter unidade (UnitConverterService)\n"
            "  2 - Listar unidades suportadas (UnitConverterService)\n"
            "  3 - Calcular operacao (CalculatorService)\n"
            "  4 - Estatisticas de lista (CalculatorService)\n"
            "  5 - Lookup no Servico de Nomes\n"
            "  6 - Bind / Rebind / Unbind manual no Servico de Nomes\n"
            "  7 - Executar demonstracao completa (--demo)\n"
            "  0 - Sair"
        )
        try:
            choice = input("Opcao> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando cliente.")
            return

        try:
            if choice == "0":
                return
            elif choice == "1":
                val = float(input("Valor: ").strip())
                src = input("Unidade origem (ex.: C, km, kg, GB): ").strip()
                dst = input("Unidade destino (ex.: F, mi, lb, MB): ").strip()
                target, resp = call_convert(ns, val, src, dst, converter_name)
                print(f"[Lookup -> {target}] {resp.formatted} (servidor: {resp.served_by})")
            elif choice == "2":
                target, resp = call_supported_units(ns, converter_name)
                print(f"[Lookup -> {target}] Unidades suportadas ({resp.served_by}):")
                for cat in resp.categories:
                    print(f"  - {cat.category}: {', '.join(cat.units)}")
            elif choice == "3":
                op = input("Operacao (add, sub, mul, div, mod, pow, sqrt): ").strip()
                a = float(input("Valor a: ").strip())
                b = 0.0 if op.lower() == "sqrt" else float(input("Valor b: ").strip())
                target, resp = call_calculate(ns, op, a, b, calculator_name)
                print(f"[Lookup -> {target}] {resp.expression} (servidor: {resp.served_by})")
            elif choice == "4":
                raw = input("Valores separados por espaco (ex.: 10 20 30): ").strip()
                values = [float(x) for x in raw.split()]
                target, resp = call_statistics(ns, values, calculator_name)
                print(
                    f"[Lookup -> {target}] count={resp.count}, sum={resp.sum:.4g}, "
                    f"mean={resp.mean:.4g}, median={resp.median:.4g}, "
                    f"min={resp.min:.4g}, max={resp.max:.4g}, std_dev={resp.std_dev:.4g} "
                    f"(servidor: {resp.served_by})"
                )
            elif choice == "5":
                name = input("Nome do servico: ").strip()
                ip, port = ns.lookup(name)
                if ip and port:
                    print(f"Encontrado: {name} -> {ip}:{port}")
                else:
                    print(f"Servico '{name}' nao encontrado.")
            elif choice == "6":
                action = input("Acao (bind / rebind / unbind): ").strip().lower()
                name = input("Nome do servico: ").strip()
                if action == "unbind":
                    print(f"Unbind('{name}') -> {ns.unbind(name)}")
                elif action in {"bind", "rebind"}:
                    ip = input("IP: ").strip()
                    port = input("Porta: ").strip()
                    status = ns.bind(name, ip, port) if action == "bind" else ns.rebind(name, ip, port)
                    print(f"{action.capitalize()}('{name}', {ip}:{port}) -> {status}")
                else:
                    print("Acao invalida.")
            elif choice == "7":
                run_demo(ns, converter_name, calculator_name)
            else:
                print("Opcao invalida.")
        except ServiceNotFoundError as exc:
            print(f"[Erro de descoberta] {exc}")
        except grpc.RpcError as err:
            print(f"[Erro gRPC {err.code().name}] {err.details()}")
        except ValueError as exc:
            print(f"[Entrada invalida] {exc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cliente gRPC com descoberta via Servico de Nomes (ASR11)."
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
        "--converter-name",
        default=const.UNIT_CONVERTER_SERVICE_NAME,
        help=f"Nome logico do conversor (padrao: {const.UNIT_CONVERTER_SERVICE_NAME}).",
    )
    parser.add_argument(
        "--calculator-name",
        default=const.CALCULATOR_SERVICE_NAME,
        help=f"Nome logico da calculadora (padrao: {const.CALCULATOR_SERVICE_NAME}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=const.RPC_TIMEOUT,
        help=f"Timeout por RPC em segundos (padrao: {const.RPC_TIMEOUT}).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Executa demonstracao completa nos dois servicos remotos.",
    )

    subparsers = parser.add_subparsers(dest="command")

    p_convert = subparsers.add_parser("convert", help="Converte uma unidade.")
    p_convert.add_argument("value", type=float)
    p_convert.add_argument("from_unit")
    p_convert.add_argument("to_unit")

    subparsers.add_parser("units", help="Lista unidades suportadas pelo conversor.")

    p_calc = subparsers.add_parser("calc", help="Executa calculo aritmetico.")
    p_calc.add_argument("operation", choices=["add", "sub", "mul", "div", "mod", "pow", "sqrt"])
    p_calc.add_argument("a", type=float)
    p_calc.add_argument("b", type=float, nargs="?", default=0.0)

    p_stats = subparsers.add_parser("stats", help="Calcula estatisticas de valores.")
    p_stats.add_argument("values", type=float, nargs="+")

    p_lookup = subparsers.add_parser("lookup", help="Consulta endereco no Servico de Nomes.")
    p_lookup.add_argument("name")

    p_bind = subparsers.add_parser("bind", help="Registra nome no Servico de Nomes.")
    p_bind.add_argument("name")
    p_bind.add_argument("ip")
    p_bind.add_argument("port")

    p_rebind = subparsers.add_parser("rebind", help="Atualiza nome no Servico de Nomes.")
    p_rebind.add_argument("name")
    p_rebind.add_argument("ip")
    p_rebind.add_argument("port")

    p_unbind = subparsers.add_parser("unbind", help="Remove nome do Servico de Nomes.")
    p_unbind.add_argument("name")

    return parser


def main() -> int:
    args = build_parser().parse_args()
    ns = NamingDirectoryClient(
        ns_host=args.ns_host,
        ns_port=args.ns_port,
        timeout=args.timeout,
    )

    try:
        if args.demo:
            run_demo(ns, args.converter_name, args.calculator_name)
            return 0

        if args.command == "convert":
            target, resp = call_convert(
                ns, args.value, args.from_unit, args.to_unit, args.converter_name
            )
            print(f"[Lookup -> {target}] {resp.formatted} (por {resp.served_by})")
            return 0

        if args.command == "units":
            target, resp = call_supported_units(ns, args.converter_name)
            print(f"[Lookup -> {target}] Unidades suportadas ({resp.served_by}):")
            for cat in resp.categories:
                print(f"  - {cat.category}: {', '.join(cat.units)}")
            return 0

        if args.command == "calc":
            target, resp = call_calculate(
                ns, args.operation, args.a, args.b, args.calculator_name
            )
            print(f"[Lookup -> {target}] {resp.expression} (por {resp.served_by})")
            return 0

        if args.command == "stats":
            target, resp = call_statistics(ns, args.values, args.calculator_name)
            print(
                f"[Lookup -> {target}] count={resp.count}, sum={resp.sum:.4g}, "
                f"mean={resp.mean:.4g}, median={resp.median:.4g}, "
                f"min={resp.min:.4g}, max={resp.max:.4g}, std_dev={resp.std_dev:.4g} "
                f"(por {resp.served_by})"
            )
            return 0

        if args.command == "lookup":
            ip, port = ns.lookup(args.name)
            if ip and port:
                print(f"{args.name} -> {ip}:{port}")
                return 0
            print(f"Servico '{args.name}' nao encontrado.")
            return 1

        if args.command == "bind":
            status = ns.bind(args.name, args.ip, args.port)
            print(f"Bind('{args.name}', {args.ip}:{args.port}) -> {status}")
            return 0 if status == "OK" else 1

        if args.command == "rebind":
            status = ns.rebind(args.name, args.ip, args.port)
            print(f"Rebind('{args.name}', {args.ip}:{args.port}) -> {status}")
            return 0 if status == "OK" else 1

        if args.command == "unbind":
            status = ns.unbind(args.name)
            print(f"Unbind('{args.name}') -> {status}")
            return 0 if status == "OK" else 1

        run_interactive(ns, args.converter_name, args.calculator_name)
        return 0
    except ServiceNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    except grpc.RpcError as err:
        print(f"Erro gRPC ({err.code().name}): {err.details()}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
