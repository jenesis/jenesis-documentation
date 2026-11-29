package @@PKG@@;

/** Computes the @@TITLE@@ hash of bytes piece by piece. */
public final class @@Name@@Hasher {

    static final long BASIS = @@BASIS@@L;
    static final long PRIME = @@PRIME@@L;
    static final long MASK = @@MASK@@L;

    private long hash = BASIS;

    public @@Name@@Hasher update(int value) {
        hash = (@@STEP@@) & MASK;
        return this;
    }

    public @@Name@@Hasher update(byte[] bytes) {
        for (byte value : bytes) {
            update(value);
        }
        return this;
    }

    /** The hash of the bytes given so far, in the lowest {@value @@Name@@Hash#BITS} bits. */
    public long value() {
        return hash;
    }
}
