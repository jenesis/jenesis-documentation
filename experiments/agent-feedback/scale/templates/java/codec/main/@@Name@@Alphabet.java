package @@PKG@@;

/** The @@TITLE@@ alphabet: @@BITS@@ bits a character. */
final class @@Name@@Alphabet {

    static final String CHARACTERS = "@@ALPHABET@@";
    static final int BITS = @@BITS@@;
    static final boolean PADDED = @@PADDED@@;
    static final boolean CASE_SENSITIVE = @@CASE_SENSITIVE@@;
    static final char PADDING = '=';

    private static final int[] VALUES = new int[128];

    static {
        java.util.Arrays.fill(VALUES, -1);
        for (int i = 0; i < CHARACTERS.length(); i++) {
            char character = CHARACTERS.charAt(i);
            VALUES[character] = i;
            if (!CASE_SENSITIVE) {
                VALUES[Character.toLowerCase(character)] = i;
                VALUES[Character.toUpperCase(character)] = i;
            }
        }
    }

    private @@Name@@Alphabet() {
    }

    static char character(int value) {
        return CHARACTERS.charAt(value);
    }

    /** The value of a character, or -1 where the alphabet does not hold it. */
    static int value(char character) {
        return character < 128 ? VALUES[character] : -1;
    }
}
