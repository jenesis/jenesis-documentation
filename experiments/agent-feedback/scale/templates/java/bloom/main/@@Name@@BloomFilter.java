package @@PKG@@;

import java.nio.charset.StandardCharsets;
import @@HASH_PKG@@.@@Name@@Hasher;

/**
 * A Bloom filter over the @@TITLE@@ hash: it never denies a key it holds, and takes a key it does not hold for one
 * it holds with a small probability. The positions of a key are derived from two hashes of it.
 */
public final class @@Name@@BloomFilter {

    private final @@Name@@BloomBits bits;
    private final int hashes;
    private int added;

    public @@Name@@BloomFilter(int bits, int hashes) {
        if (hashes < 1) {
            throw new IllegalArgumentException("A filter needs at least one hash, not " + hashes);
        }
        this.bits = new @@Name@@BloomBits(bits);
        this.hashes = hashes;
    }

    /** A filter sized for a number of keys and a probability of answering wrongly. */
    public static @@Name@@BloomFilter forKeys(int keys, double falsePositives) {
        int bits = @@Name@@BloomSizing.bits(keys, falsePositives);
        return new @@Name@@BloomFilter(bits, @@Name@@BloomSizing.hashes(keys, bits));
    }

    /** Adds a key and answers whether the filter changed, which it does not for a key it holds. */
    public boolean add(byte[] key) {
        long first = new @@Name@@Hasher().update(key).value();
        long second = new @@Name@@Hasher().update(key).update(0x5F).value() | 1;
        boolean changed = false;
        for (int i = 0; i < hashes; i++) {
            changed |= bits.set((int) Long.remainderUnsigned(first + i * second, bits.size()));
        }
        added += changed ? 1 : 0;
        return changed;
    }

    public boolean add(String key) {
        return add(key.getBytes(StandardCharsets.UTF_8));
    }

    public boolean mightContain(byte[] key) {
        long first = new @@Name@@Hasher().update(key).value();
        long second = new @@Name@@Hasher().update(key).update(0x5F).value() | 1;
        for (int i = 0; i < hashes; i++) {
            if (!bits.get((int) Long.remainderUnsigned(first + i * second, bits.size()))) {
                return false;
            }
        }
        return true;
    }

    public boolean mightContain(String key) {
        return mightContain(key.getBytes(StandardCharsets.UTF_8));
    }

    /** Adds every key of another filter of the same size and number of hashes. */
    public void merge(@@Name@@BloomFilter other) {
        if (other.bits.size() != bits.size() || other.hashes != hashes) {
            throw new IllegalArgumentException("Only filters of one size and number of hashes can be merged");
        }
        bits.or(other.bits);
        added += other.added;
    }

    public int bits() {
        return bits.size();
    }

    public int hashes() {
        return hashes;
    }

    /** The number of bits that are set. */
    public int setBits() {
        return bits.cardinality();
    }

    /** The number of additions that changed the filter. */
    public int added() {
        return added;
    }
}
