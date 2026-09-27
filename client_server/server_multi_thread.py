from datetime import date, timedelta
import json
from itertools import cycle
from socket import AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR, socket
from threading import Lock, Thread

from constCS import BIND_HOST, PORT


TICKS = [
    {"pair": "USDBRL", "bid": 5.4012, "ask": 5.4148},
    {"pair": "USDBRL", "bid": 5.4031, "ask": 5.4172},
    {"pair": "USDBRL", "bid": 5.3987, "ask": 5.4129},
    {"pair": "USDBRL", "bid": 5.4068, "ask": 5.4210},
    {"pair": "EURBRL", "bid": 6.3310, "ask": 6.3545},
    {"pair": "EURBRL", "bid": 6.3275, "ask": 6.3490},
    {"pair": "EURBRL", "bid": 6.3342, "ask": 6.3578},
    {"pair": "CNYBRL", "bid": 0.7621, "ask": 0.7664},
    {"pair": "CNYBRL", "bid": 0.7618, "ask": 0.7659},
    {"pair": "CNYBRL", "bid": 0.7630, "ask": 0.7672},
]

tick_stream = cycle(TICKS)
tick_stream_lock = Lock()

def next_business_day(current_date):
    next_date = current_date + timedelta(days=1)
    while next_date.weekday() >= 5:
        next_date += timedelta(days=1)
    return next_date

def spot_settlement_date(trade_date=None):
    settlement = trade_date or date.today()
    for _ in range(2):
        settlement = next_business_day(settlement)
    return settlement

def get_tick(pair):
    pair = pair.upper()
    with tick_stream_lock:
        for _ in range(len(TICKS)):
            tick = next(tick_stream)
            if tick["pair"] == pair:
                return tick
    raise ValueError(f"Par de moedas nao suportado: {pair}")

def quote(request):
    pair = request.get("pair", "").upper()
    side = request.get("side", "").lower()
    notional = float(request.get("notional", 0))

    if side not in ["buy", "sell"]:
        raise ValueError("side deve ser buy ou sell")
    if notional <= 0:
        raise ValueError("notional deve ser maior que zero")

    tick = get_tick(pair)
    price = tick["ask"] if side == "buy" else tick["bid"]
    total = notional * price

    return {
        "pair": pair,
        "side": side,
        "notional": notional,
        "price": price,
        "settlement_date": spot_settlement_date().isoformat(),
        "total": round(total, 2),
        "currency": pair[-3:],
    }

def convert(request):
    pair = request.get("pair", "").upper()
    amount = float(request.get("amount", 0))

    if amount <= 0:
        raise ValueError("amount deve ser maior que zero")

    tick = get_tick(pair)
    mid = (tick["bid"] + tick["ask"]) / 2
    converted_amount = amount * mid

    return {
        "pair": pair,
        "amount": amount,
        "rate": round(mid, 6),
        "converted_amount": round(converted_amount, 2),
        "from_currency": pair[:3],
        "to_currency": pair[-3:],
    }


def settlement(request):
    trade_date_text = request.get("trade_date")
    trade_date = date.fromisoformat(trade_date_text) if trade_date_text else date.today()

    return {
        "trade_date": trade_date.isoformat(),
        "settlement_date": spot_settlement_date(trade_date).isoformat(),
        "convention": "spot D+2, pulando sabado e domingo",
    }

def market(_request):
    pairs = sorted({tick["pair"] for tick in TICKS})
    return {
        "pairs": pairs,
        "tick_count": len(TICKS),
    }

OPERATIONS = {
    "quote": quote,
    "convert": convert,
    "settlement": settlement,
    "market": market,
}

def process_request(raw_request):
    try:
        request = json.loads(raw_request)
        operation_name = request.get("operation")

        if operation_name not in OPERATIONS:
            raise ValueError(f"Operacao nao suportada: {operation_name}")

        result = OPERATIONS[operation_name](request)
        return {
            "ok": True,
            "operation": operation_name,
            "result": result,
        }
    except Exception as error:
        return {
            "ok": False,
            "error": str(error),
        }

# A thread termina automaticamente quando esta funcao chega ao return implicito.
def execute_request(connection, address, raw_request):
    with connection:
        print(f"Processing request from {address}")
        response = process_request(raw_request)
        connection.sendall(json.dumps(response).encode("utf-8"))


def main():
    server_socket = socket(AF_INET, SOCK_STREAM)
    server_socket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
    server_socket.bind((BIND_HOST, PORT))
    server_socket.listen(1)
    print(f"FX Spot server listening on {BIND_HOST}:{PORT}")

    # Sem dados, a thread principal fecha a conexao, pois nenhuma nova thread sera criada.
    while True:
        connection, address = server_socket.accept()
        print(f"Client connected: {address}")

        data = connection.recv(4096)
        if not data:
            connection.close()
            continue

        raw_request = data.decode("utf-8")
        print(f"Request: {raw_request}")

        request_thread = Thread(
            target=execute_request,
            args=(connection, address, raw_request),
        )
        request_thread.start()

if __name__ == "__main__":
    main()
