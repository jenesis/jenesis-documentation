package @@PKG@@;

/** A fixed number of bits, all clear at first. */
final class @@Name@@BloomBits {

    private final long[] words;
    private final int size;

    @@Name@@BloomBits(int size) {
        if (size < 1) {
            throw new IllegalArgumentException("A filter needs at least one bit, not " + size);
        }
        this.size = size;
        this.words = new long[(size + 63) / 64];
    }

    int size() {
        return size;
    }

    /** Sets a bit and answers whether it was clear before. */
    boolean set(int index) {
        long bit = 1L << (index & 63);
        boolean clear = (words[index >>> 6] & bit) == 0;
        words[index >>> 6] |= bit;
        return clear;
    }

    boolean get(int index) {
        return (words[index >>> 6] & 1L << (index & 63)) != 0;
    }

    int cardinality() {
        int count = 0;
        for (long word : words) {
            count += Long.bitCount(word);
        }
        return count;
    }

    void or(@@Name@@BloomBits other) {
        for (int i = 0; i < words.length; i++) {
            words[i] |= other.words[i];
        }
    }
}
