import os

# Original repo default: '32.195.37.234' (EC2)
IP_ADD = os.getenv('REST_HOST', '127.0.0.1')
PORT = int(os.getenv('REST_PORT', '5678'))
