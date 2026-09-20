import argparse
import json

from socket import AF_INET, SOCK_STREAM, socket
from constCS import HOST, PORT

EXAMPLES = {
    "quote": {
        "operation": "quote",
        "pair": "EURBRL",
        "side": "buy",
        "notional": 10000,
    },
    "convert": {
        "operation": "convert",
        "pair": "CNYBRL",
        "amount": 25000,
    },
    "settlement": {
        "operation": "settlement",
    },
    "market": {
        "operation": "market",
    },
}

def build_request(args):
    if args.raw:
        return json.loads(args.raw)

    request = {"operation": args.operation}

    if args.operation == "quote":
        request.update({
            "pair": args.pair,
            "side": args.side,
            "notional": args.notional,
        })
    elif args.operation == "convert":
        request.update({
            "pair": args.pair,
            "amount": args.amount,
        })
    elif args.operation == "settlement" and args.trade_date:
        request["trade_date"] = args.trade_date

    return request


def send_request(request):
    client_socket = socket(AF_INET, SOCK_STREAM)
    client_socket.connect((HOST, PORT))
    client_socket.sendall(json.dumps(request).encode("utf-8"))
    response = client_socket.recv(4096)
    client_socket.close()
    return json.loads(response.decode("utf-8"))

def main():
    parser = argparse.ArgumentParser(description="Cliente TCP para cotacoes FX spot.")
    parser.add_argument(
        "operation",
        nargs="?",
        choices=["quote", "convert", "settlement", "market"],
        default="quote",
        help="Operacao remota a executar.",
    )
    parser.add_argument("--pair", default="EURBRL", help="Par de moedas, exemplo: EURBRL ou CNYBRL.")
    parser.add_argument("--side", choices=["buy", "sell"], default="buy", help="Lado da cotacao.")
    parser.add_argument("--notional", type=float, default=10000, help="Valor nocional da cotacao.")
    parser.add_argument("--amount", type=float, default=10000, help="Valor a converter.")
    parser.add_argument("--trade-date", help="Data de negociacao no formato YYYY-MM-DD.")
    parser.add_argument("--raw", help="JSON completo da requisicao.")
    parser.add_argument(
        "--examples",
        action="store_true",
        help="Mostra exemplos de requisicao e encerra.",
    )
    args = parser.parse_args()

    if args.examples:
        print(json.dumps(EXAMPLES, indent=2))
        return

    request = build_request(args)
    response = send_request(request)

    print("Request:")
    print(json.dumps(request, indent=2))
    print("Response:")
    print(json.dumps(response, indent=2))


if __name__ == "__main__":
    main()
