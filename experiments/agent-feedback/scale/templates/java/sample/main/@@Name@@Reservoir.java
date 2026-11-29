package @@PKG@@;

import java.util.Arrays;
import @@RANDOM_PKG@@.@@Name@@Random;

/**
 * Keeps a sample of fixed size from a stream of unknown length, drawn with a @@TITLE@@ generator: after any number of
 * values, each value seen so far is in the sample with the same probability.
 */
public final class @@Name@@Reservoir {

    private final long[] sample;
    private final @@Name@@Random random;
    private long seen;

    public @@Name@@Reservoir(int size, @@Name@@Random random) {
        if (size < 1) {
            throw new IllegalArgumentException("A sample holds at least one value, not " + size);
        }
        this.sample = new long[size];
        this.random = random;
    }

    public void offer(long value) {
        if (seen < sample.length) {
            sample[(int) seen] = value;
        } else if (seen < Integer.MAX_VALUE) {
            int slot = random.nextInt((int) seen + 1);
            if (slot < sample.length) {
                sample[slot] = value;
            }
        } else {
            throw new IllegalStateException("The stream is too long to sample");
        }
        seen++;
    }

    /** The number of values offered so far. */
    public long seen() {
        return seen;
    }

    /** The sample: every value offered while fewer than its size were, and that many values afterwards. */
    public long[] sample() {
        return Arrays.copyOf(sample, (int) Math.min(seen, sample.length));
    }
}
