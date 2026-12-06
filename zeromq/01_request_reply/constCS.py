import os

BIND_HOST = os.getenv("ZMQ_CS_BIND", "0.0.0.0")
HOST = os.getenv("ZMQ_CS_HOST", "127.0.0.1")
PORT1 = os.getenv("ZMQ_CS_PORT1", "4567")
PORT2 = os.getenv("ZMQ_CS_PORT2", "4568")
TIMEOUT_MS = int(os.getenv("ZMQ_CS_TIMEOUT_MS", "5000"))
