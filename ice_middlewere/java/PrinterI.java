import com.zeroc.Ice.Current;

public class PrinterI implements Demo.Printer {
    @Override
    public String printString(String s, Current current) {
        System.out.println("[Java Server] printString: " + s);
        return s + "*";
    }

    @Override
    public String printUpperCase(String s, Current current) {
        String result = s.toUpperCase();
        System.out.println("[Java Server] printUpperCase: " + result);
        return result;
    }

    @Override
    public int countCharacters(String s, Current current) {
        System.out.println("[Java Server] countCharacters: " + s);
        return s.length();
    }
}
