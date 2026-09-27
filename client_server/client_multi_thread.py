import argparse
import json

from socket import AF_INET, SOCK_STREAM, socket
from threading import Thread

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

# Todas as threads iniciam antes dos joins; cada join bloqueia apenas a thread principal
# ate sua thread terminar. As demais continuam e podem ja ter terminado no proprio join.
def send_requests(request, num_threads):
    responses = [None] * num_threads
    errors = [None] * num_threads

    def request_worker(index):
        try:
            responses[index] = send_request(request)
        except Exception as error:
            errors[index] = error

    request_threads = [
        Thread(target=request_worker, args=(index,))
        for index in range(num_threads)
    ]

    for request_thread in request_threads:
        request_thread.start()

    for request_thread in request_threads:
        request_thread.join()

    for error in errors:
        if error is not None:
            raise error

    return responses

def positive_int(value):
    parsed_value = int(value)
    if parsed_value <= 0:
        raise argparse.ArgumentTypeError("num-threads deve ser maior que zero")
    return parsed_value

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
        "--num-threads",
        type=positive_int,
        default=1,
        help="Quantidade de requisicoes simultaneas, uma por thread.",
    )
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
    responses = send_requests(request, args.num_threads)

    if args.num_threads == 1:
        print("Request:")
        print(json.dumps(request, indent=2))
        print("Response:")
        print(json.dumps(responses[0], indent=2))
        return

    for index, response in enumerate(responses, start=1):
        print(f"Request {index}:")
        print(json.dumps(request, indent=2))
        print(f"Response {index}:")
        print(json.dumps(response, indent=2))


if __name__ == "__main__":
    main()
