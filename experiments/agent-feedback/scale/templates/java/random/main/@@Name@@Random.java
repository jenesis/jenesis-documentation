package @@PKG@@;

/**
 * The @@TITLE@@ linear congruential generator: a state of @@STATE_BITS@@ bits, of which each step yields @@OUT_BITS@@.
 * The same seed gives the same numbers on every platform. Not for cryptography.
 */
public final class @@Name@@Random {

    static final long MULTIPLIER = @@MULTIPLIER@@L;
    static final long INCREMENT = @@INCREMENT@@L;
    static final long MASK = @@MASK@@L;
    static final int SHIFT = @@SHIFT@@;
    static final int OUT_BITS = @@OUT_BITS@@;

    private long state;

    public @@Name@@Random(long seed) {
        this.state = seed & MASK;
    }

    /** The state the next number is computed from. */
    public long state() {
        return state;
    }

    void state(long state) {
        this.state = state & MASK;
    }

    /** Moves to the next state and returns the {@value #OUT_BITS} bits it yields. */
    long step() {
        state = state * MULTIPLIER + INCREMENT & MASK;
        return state >>> SHIFT & (1L << OUT_BITS) - 1;
    }

    /** The next {@code bits} random bits, from 1 to 32 of them, in the low bits of the result. */
    public int next(int bits) {
        if (bits < 1 || bits > 32) {
            throw new IllegalArgumentException("Between 1 and 32 bits can be drawn, not " + bits);
        }
        long drawn = 0;
        int have = 0;
        while (have < bits) {
            drawn = drawn << OUT_BITS | step();
            have += OUT_BITS;
        }
        return (int) (drawn >>> have - bits);
    }

    /** A number from 0 up to, but not including, {@code bound}, each equally likely. */
    public int nextInt(int bound) {
        if (bound < 1) {
            throw new IllegalArgumentException("The bound must be positive, not " + bound);
        }
        if ((bound & -bound) == bound) {
            return (int) ((long) bound * next(31) >> 31);
        }
        long limit = (1L << 31) - (1L << 31) % bound;
        long drawn;
        do {
            drawn = next(31);
        } while (drawn >= limit);
        return (int) (drawn % bound);
    }

    /** A number from 0 up to, but not including, 1. */
    public double nextDouble() {
        return (((long) next(26) << 27) + next(27)) * 0x1.0p-53;
    }

    public boolean nextBoolean() {
        return next(1) != 0;
    }
}
