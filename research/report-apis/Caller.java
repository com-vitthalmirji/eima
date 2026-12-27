import report.Payout;
import java.util.Arrays;

public final class Caller {
    private static volatile long observed;

    private static void expect(long expected, long... values) {
        if (Payout.sum(values) != expected) throw new AssertionError();
    }

    private static void reject(long... values) {
        try {
            Payout.sum(values);
            throw new AssertionError("overflow accepted");
        } catch (ArithmeticException expected) {}
    }

    public static void main(String[] args) {
        expect(0);
        expect(1000, 1200, -200);
        expect(1000, 1300, -300);
        expect(0, 100, -100);
        reject(Long.MAX_VALUE, 1, -1);
        reject(Long.MIN_VALUE, -1);
        try {
            Payout.sum(null);
            throw new AssertionError("null accepted");
        } catch (NullPointerException expected) {}
        expect(3, 1, 2);
        long[] batch = new long[65536];
        Arrays.fill(batch, -2);
        expect(-131072, batch);
        if (args.length == 0) return;

        long[] elapsed = new long[101];
        for (int i = -500; i < elapsed.length; i++) {
            batch[0] = i;
            long start = System.nanoTime();
            observed = Payout.sum(batch);
            long duration = System.nanoTime() - start;
            if (observed != i - 131070L) throw new AssertionError();
            if (i >= 0) elapsed[i] = duration;
        }
        Arrays.sort(elapsed);
        System.out.println(args[0] + " median ns " + elapsed[50]);
    }
}
