package @@PKG@@;

import java.util.Arrays;

/** Appends the @@TITLE@@ checksum to a message, the highest byte first, and checks a message that carries one. */
public final class @@Name@@Trailer {

    /** The number of bytes the checksum takes. */
    public static final int LENGTH = @@Name@@.WIDTH / 8;

    private @@Name@@Trailer() {
    }

    public static byte[] append(byte[] message) {
        byte[] result = Arrays.copyOf(message, message.length + LENGTH);
        write(@@Name@@.of(message), result, message.length);
        return result;
    }

    /** Whether the bytes end with the checksum of what precedes it. */
    public static boolean verify(byte[] bytes) {
        if (bytes.length < LENGTH) {
            return false;
        }
        int length = bytes.length - LENGTH;
        return @@Name@@.of(bytes, 0, length) == read(bytes, length);
    }

    /** The message without its checksum, or an {@link IllegalArgumentException} where the checksum does not match. */
    public static byte[] strip(byte[] bytes) {
        if (!verify(bytes)) {
            throw new IllegalArgumentException("The checksum does not match the message");
        }
        return Arrays.copyOf(bytes, bytes.length - LENGTH);
    }

    public static void write(long checksum, byte[] target, int offset) {
        for (int i = 0; i < LENGTH; i++) {
            target[offset + i] = (byte) (checksum >>> 8 * (LENGTH - 1 - i));
        }
    }

    public static long read(byte[] source, int offset) {
        long checksum = 0;
        for (int i = 0; i < LENGTH; i++) {
            checksum = checksum << 8 | source[offset + i] & 0xFF;
        }
        return checksum;
    }
}
