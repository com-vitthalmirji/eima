package report;

/** Research API for ordered signed cents. Use one backend per JVM. */
public final class Payout {
    private static final boolean useNative = load();

    private static boolean load() {
        String path = System.getProperty("payout.library");
        if (path == null) return false;
        System.load(path);
        return true;
    }

    private Payout() {}

    private static native long nativeSum(long[] cents);

    public static long sum(long[] cents) {
        if (useNative) return nativeSum(cents);
        long total = 0;
        for (long value : cents) total = Math.addExact(total, value);
        return total;
    }
}
