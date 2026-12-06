import sys, Ice
import Demo

class PrinterI(Demo.Printer):
    def printString(self, s, current=None):
        print(f"[Python Server] printString: {s}")
        return s + "*"

    def printUpperCase(self, s, current=None):
        result = s.upper()
        print(f"[Python Server] printUpperCase: {result}")
        return result

    def countCharacters(self, s, current=None):
        print(f"[Python Server] countCharacters: {s}")
        return len(s)

positional = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
port = positional[0] if len(positional) > 0 else "5678"

with Ice.initialize(sys.argv) as communicator:
    adapter = communicator.createObjectAdapterWithEndpoints("SimpleAdapter", f"default -p {port}")
    obj = PrinterI()
    adapter.add(obj, Ice.Identity("SimplePrinter"))
    adapter.activate()

    print(f"Python Server listening on port {port}...")
    communicator.waitForShutdown()
