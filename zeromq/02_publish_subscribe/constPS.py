import os

BIND_HOST = os.getenv("ZMQ_PS_BIND", "0.0.0.0")
HOST = os.getenv("ZMQ_PS_HOST", "127.0.0.1")
PORT = os.getenv("ZMQ_PS_PORT", "4567")
DEFAULT_INTERVAL = float(os.getenv("ZMQ_PS_INTERVAL", "2.0"))
ALL_TOPICS = ("TIME", "METRICS", "SENSOR", "ALERT")
