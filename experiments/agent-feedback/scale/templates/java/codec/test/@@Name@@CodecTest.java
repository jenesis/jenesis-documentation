package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import @@PKG@@.@@Name@@Codec;
import @@PKG@@.@@Name@@Exception;
import org.junit.jupiter.api.Test;

class @@Name@@CodecTest {

    /** Each row: a text and its encoding. */
    private static final String[][] VECTORS = {
@@VECTOR_ROWS@@
    };

    @Test
    void encodesTheKnownVectors() {
        for (String[] vector : VECTORS) {
            assertEquals(vector[1], @@Name@@Codec.encode(vector[0].getBytes(StandardCharsets.UTF_8)));
        }
    }

    @Test
    void decodesTheKnownVectors() {
        for (String[] vector : VECTORS) {
            assertEquals(vector[0], new String(@@Name@@Codec.decode(vector[1]), StandardCharsets.UTF_8));
        }
    }

    @Test
    void roundTripsEveryLength() {
        long state = @@SEED@@L;
        for (int length = 0; length < 600; length++) {
            byte[] bytes = new byte[length];
            for (int i = 0; i < length; i++) {
                state = state * 6364136223846793005L + 1442695040888963407L;
                bytes[i] = (byte) (state >>> 56);
            }
            String text = @@Name@@Codec.encode(bytes);
            assertEquals(@@Name@@Codec.encodedLength(length), text.length());
            assertArrayEquals(bytes, @@Name@@Codec.decode(text));
        }
    }

    @Test
    void refusesWhatIsNotAnEncoding() {
        @@Name@@Exception refused = assertThrows(@@Name@@Exception.class, () -> @@Name@@Codec.decode("@@BAD_TEXT@@"));
        assertEquals(@@BAD_POSITION@@, refused.position());
        assertFalse(@@Name@@Codec.isValid("@@TRUNCATED@@"));
        assertTrue(@@Name@@Codec.isValid(""));
        assertTrue(@@Name@@Codec.isValid(VECTORS[VECTORS.length - 1][1]));
    }
}
