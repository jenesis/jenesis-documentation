package @@PKG@@;

/** Computes the @@TITLE@@ checksum of bytes, at once or piece by piece. */
public final class @@Name@@ {

    /** The number of bits of a checksum. */
    public static final int WIDTH = @@Name@@Table.WIDTH;

    private long register = @@Name@@Table.INITIAL;

    public static long of(byte[] bytes) {
        return of(bytes, 0, bytes.length);
    }

    public static long of(byte[] bytes, int offset, int length) {
        return new @@Name@@().update(bytes, offset, length).value();
    }

    public @@Name@@ update(int value) {
        register = @@Name@@Table.step(register, value);
        return this;
    }

    public @@Name@@ update(byte[] bytes) {
        return update(bytes, 0, bytes.length);
    }

    public @@Name@@ update(byte[] bytes, int offset, int length) {
        if (offset < 0 || length < 0 || offset + length > bytes.length) {
            throw new IndexOutOfBoundsException("No " + length + " bytes at " + offset + " of " + bytes.length);
        }
        long current = register;
        for (int i = offset; i < offset + length; i++) {
            current = @@Name@@Table.step(current, bytes[i]);
        }
        register = current;
        return this;
    }

    /** The checksum of the bytes given so far; more bytes may follow. */
    public long value() {
        return @@Name@@Table.finish(register);
    }

    public @@Name@@ reset() {
        register = @@Name@@Table.INITIAL;
        return this;
    }
}
