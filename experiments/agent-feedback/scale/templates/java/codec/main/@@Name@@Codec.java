package @@PKG@@;

import java.io.ByteArrayOutputStream;

/** Encodes bytes as @@TITLE@@ text and decodes them again. */
public final class @@Name@@Codec {

    private @@Name@@Codec() {
    }

    public static String encode(byte[] bytes) {
        StringBuilder text = new StringBuilder(encodedLength(bytes.length));
        int buffer = 0;
        int bits = 0;
        for (byte value : bytes) {
            buffer = buffer << 8 | value & 0xFF;
            bits += 8;
            while (bits >= @@Name@@Alphabet.BITS) {
                bits -= @@Name@@Alphabet.BITS;
                text.append(@@Name@@Alphabet.character(buffer >>> bits & mask()));
            }
            buffer &= (1 << bits) - 1;
        }
        if (bits > 0) {
            text.append(@@Name@@Alphabet.character(buffer << @@Name@@Alphabet.BITS - bits & mask()));
        }
        if (@@Name@@Alphabet.PADDED) {
            while (text.length() % group() != 0) {
                text.append(@@Name@@Alphabet.PADDING);
            }
        }
        return text.toString();
    }

    public static byte[] decode(String text) {
        int end = text.length();
        if (@@Name@@Alphabet.PADDED) {
            if (end % group() != 0) {
                throw new @@Name@@Exception("The text is not padded to groups of " + group(), end);
            }
            while (end > 0 && text.charAt(end - 1) == @@Name@@Alphabet.PADDING) {
                end--;
            }
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream(end * @@Name@@Alphabet.BITS / 8);
        int buffer = 0;
        int bits = 0;
        for (int i = 0; i < end; i++) {
            int value = @@Name@@Alphabet.value(text.charAt(i));
            if (value < 0) {
                throw new @@Name@@Exception("Not a character of the alphabet: " + text.charAt(i), i);
            }
            buffer = buffer << @@Name@@Alphabet.BITS | value;
            bits += @@Name@@Alphabet.BITS;
            if (bits >= 8) {
                bits -= 8;
                bytes.write(buffer >>> bits);
                buffer &= (1 << bits) - 1;
            }
        }
        if (bits >= @@Name@@Alphabet.BITS || buffer != 0) {
            throw new @@Name@@Exception("The text ends inside a byte", end);
        }
        return bytes.toByteArray();
    }

    /** The number of characters {@code length} bytes are written with. */
    public static int encodedLength(int length) {
        int characters = (length * 8 + @@Name@@Alphabet.BITS - 1) / @@Name@@Alphabet.BITS;
        return @@Name@@Alphabet.PADDED ? (characters + group() - 1) / group() * group() : characters;
    }

    public static boolean isValid(String text) {
        try {
            decode(text);
            return true;
        } catch (@@Name@@Exception e) {
            return false;
        }
    }

    private static int mask() {
        return (1 << @@Name@@Alphabet.BITS) - 1;
    }

    /** The number of characters that hold a whole number of bytes. */
    private static int group() {
        return switch (@@Name@@Alphabet.BITS) {
            case 5 -> 8;
            case 6 -> 4;
            default -> 2;
        };
    }
}
