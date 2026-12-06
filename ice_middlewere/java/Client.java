import com.zeroc.Ice.Communicator;
import com.zeroc.Ice.ObjectPrx;
import com.zeroc.Ice.Util;

public class Client {
    public static void main(String[] args) {
        String host = "localhost";
        String port = "5678";
        int pos = 0;
        for (String arg : args) {
            if (!arg.startsWith("--")) {
                if (pos == 0) {
                    host = arg;
                } else if (pos == 1) {
                    port = arg;
                }
                pos++;
            }
        }

        try (Communicator communicator = Util.initialize(args)) {
            ObjectPrx base = communicator.stringToProxy(
                "SimplePrinter:tcp -h " + host + " -p " + port
            );
            Demo.PrinterPrx printer = Demo.PrinterPrx.checkedCast(base);
            if (printer == null) {
                throw new RuntimeException("Invalid proxy");
            }

            System.out.println(printer.printString("Hello World from Java Client!"));
            System.out.println(printer.printUpperCase("Middleware with Ice"));
            System.out.println(printer.countCharacters("Middleware with Ice"));
        } catch (Exception e) {
            e.printStackTrace();
            System.exit(1);
        }
    }
}
