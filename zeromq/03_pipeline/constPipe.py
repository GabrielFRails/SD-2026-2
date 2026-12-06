import os

BIND_HOST = os.getenv("ZMQ_PIPE_BIND", "0.0.0.0")

SRC1 = os.getenv("ZMQ_PIPE_SRC1", "127.0.0.1")
SRC2 = os.getenv("ZMQ_PIPE_SRC2", "127.0.0.1")
PORT1 = os.getenv("ZMQ_PIPE_PORT1", "4567")
PORT2 = os.getenv("ZMQ_PIPE_PORT2", "4568")

SINK_HOST = os.getenv("ZMQ_PIPE_SINK_HOST", "127.0.0.1")
SINK_PORT = os.getenv("ZMQ_PIPE_SINK_PORT", "4569")
