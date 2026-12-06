import sys, Ice
import Demo

positional = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
host = positional[0] if len(positional) > 0 else "localhost"
port = positional[1] if len(positional) > 1 else "5678"

with Ice.initialize(sys.argv) as communicator:
    base = communicator.stringToProxy(f"SimplePrinter:tcp -h {host} -p {port}")
    printer = Demo.PrinterPrx.checkedCast(base)
    if not printer:
        raise RuntimeError("Invalid proxy")

    print(printer.printString("Hello World from Python Client!"))
    print(printer.printUpperCase("Middleware with Ice"))
    print(printer.countCharacters("Middleware with Ice"))
