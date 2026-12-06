import com.zeroc.Ice.Communicator;
import com.zeroc.Ice.ObjectAdapter;
import com.zeroc.Ice.Util;

public class Server {
    public static void main(String[] args) {
        String port = "5678";
        for (String arg : args) {
            if (!arg.startsWith("--")) {
                port = arg;
                break;
            }
        }

        try (Communicator communicator = Util.initialize(args)) {
            ObjectAdapter adapter = communicator.createObjectAdapterWithEndpoints(
                "SimpleAdapter", "default -p " + port
            );
            com.zeroc.Ice.Object object = new PrinterI();
            adapter.add(object, Util.stringToIdentity("SimplePrinter"));
            adapter.activate();

            System.out.println("Java Server listening on port " + port + "...");
            communicator.waitForShutdown();
        } catch (Exception e) {
            e.printStackTrace();
            System.exit(1);
        }
    }
}
