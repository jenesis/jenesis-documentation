package @@PKG@@;

/** Writes a @@TITLE@@ hash as {@value #LENGTH} hexadecimal digits and reads it back. */
public final class @@Name@@Fingerprint {

    /** The number of digits a hash is written with. */
    public static final int LENGTH = @@Name@@Hash.BITS / 4;

    private static final String DIGITS = "0123456789abcdef";

    private @@Name@@Fingerprint() {
    }

    public static String of(String text) {
        return format(@@Name@@Hash.hash(text));
    }

    public static String format(long hash) {
        char[] digits = new char[LENGTH];
        for (int i = 0; i < LENGTH; i++) {
            digits[i] = DIGITS.charAt((int) (hash >>> 4 * (LENGTH - 1 - i)) & 0xF);
        }
        return new String(digits);
    }

    public static long parse(String fingerprint) {
        if (fingerprint.length() != LENGTH) {
            throw new IllegalArgumentException("A fingerprint has " + LENGTH + " digits, not " + fingerprint.length());
        }
        long hash = 0;
        for (int i = 0; i < LENGTH; i++) {
            int digit = DIGITS.indexOf(Character.toLowerCase(fingerprint.charAt(i)));
            if (digit < 0) {
                throw new IllegalArgumentException("Not a hexadecimal digit: " + fingerprint.charAt(i));
            }
            hash = hash << 4 | digit;
        }
        return hash;
    }
}
