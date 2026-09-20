import os

BIND_HOST = os.getenv("FX_BIND_HOST", "0.0.0.0")
HOST = os.getenv("FX_HOST", "127.0.0.1")
PORT = int(os.getenv("FX_PORT", "5678"))
