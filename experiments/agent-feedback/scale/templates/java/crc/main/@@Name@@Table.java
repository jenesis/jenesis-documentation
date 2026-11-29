package @@PKG@@;

/** The parameters of @@TITLE@@ and the table its bytes are folded in with. */
final class @@Name@@Table {

    static final int WIDTH = @@WIDTH@@;
    static final long POLYNOMIAL = @@POLY@@L;
    static final long INITIAL = @@INIT@@L;
    static final boolean REFLECT_IN = @@REFIN@@;
    static final boolean REFLECT_OUT = @@REFOUT@@;
    static final long XOR_OUT = @@XOROUT@@L;
    static final long MASK = (1L << WIDTH) - 1;

    private static final long[] TABLE = new long[256];

    static {
        long top = 1L << WIDTH - 1;
        for (int value = 0; value < 256; value++) {
            long register = (long) value << WIDTH - 8;
            for (int bit = 0; bit < 8; bit++) {
                register = (register & top) != 0 ? register << 1 ^ POLYNOMIAL : register << 1;
            }
            TABLE[value] = register & MASK;
        }
    }

    private @@Name@@Table() {
    }

    /** Folds one byte into the register. */
    static long step(long register, int value) {
        int input = REFLECT_IN ? (int) reflect(value & 0xFF, 8) : value & 0xFF;
        return (TABLE[(int) (register >>> WIDTH - 8 ^ input) & 0xFF] ^ register << 8) & MASK;
    }

    /** Turns the register into the checksum. */
    static long finish(long register) {
        return ((REFLECT_OUT ? reflect(register, WIDTH) : register) ^ XOR_OUT) & MASK;
    }

    /** The lowest {@code bits} bits of the value in the opposite order. */
    static long reflect(long value, int bits) {
        long reflected = 0;
        for (int bit = 0; bit < bits; bit++) {
            reflected = reflected << 1 | value >>> bit & 1;
        }
        return reflected;
    }
}
