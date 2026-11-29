package @@PKG@@;

/** The arithmetic of a Bloom filter: how large to make one, and how often it errs. */
public final class @@Name@@BloomSizing {

    private @@Name@@BloomSizing() {
    }

    /** The number of bits at which a filter of {@code keys} keys answers wrongly with the given probability. */
    public static int bits(int keys, double falsePositives) {
        if (keys < 1 || !(falsePositives > 0 && falsePositives < 1)) {
            throw new IllegalArgumentException("A filter is sized for at least one key and a probability between 0 and 1");
        }
        double bits = -keys * Math.log(falsePositives) / (Math.log(2) * Math.log(2));
        return (int) Math.min(Integer.MAX_VALUE - 64, Math.ceil(bits));
    }

    /** The number of hashes that errs least for a filter of {@code bits} bits holding {@code keys} keys. */
    public static int hashes(int keys, int bits) {
        return Math.max(1, (int) Math.round((double) bits / keys * Math.log(2)));
    }

    /** The probability that a filter answers yes for a key it does not hold. */
    public static double falsePositives(int keys, int bits, int hashes) {
        return Math.pow(1 - Math.exp(-(double) hashes * keys / bits), hashes);
    }
}
