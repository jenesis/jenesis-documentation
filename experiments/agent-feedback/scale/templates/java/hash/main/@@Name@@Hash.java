package @@PKG@@;

import java.nio.charset.StandardCharsets;

/** The @@TITLE@@ hash: @@BITS@@ bits, not for cryptography. */
public final class @@Name@@Hash {

    /** The number of bits of a hash. */
    public static final int BITS = @@BITS@@;

    private @@Name@@Hash() {
    }

    public static long hash(byte[] bytes) {
        return new @@Name@@Hasher().update(bytes).value();
    }

    /** The hash of the text's UTF-8 bytes. */
    public static long hash(String text) {
        return hash(text.getBytes(StandardCharsets.UTF_8));
    }

    /** The bucket, from 0 up to but not including {@code buckets}, that a hash falls into. */
    public static int bucket(long hash, int buckets) {
        if (buckets < 1) {
            throw new IllegalArgumentException("There is at least one bucket, not " + buckets);
        }
        return (int) Long.remainderUnsigned(hash, buckets);
    }
}
