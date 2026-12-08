import os

# Original repo default: '32.195.37.234' (EC2)
IP = os.getenv('GRPC_HOST', '127.0.0.1')
PORT = os.getenv('GRPC_PORT', '50051')
