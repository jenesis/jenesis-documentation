package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import @@PKG@@.@@Name@@;
import @@PKG@@.@@Name@@Trailer;
import org.junit.jupiter.api.Test;

class @@Name@@Test {

    private static byte[] ascii(String text) {
        return text.getBytes(StandardCharsets.US_ASCII);
    }

    private static byte[] noise(int length, long seed) {
        byte[] bytes = new byte[length];
        long state = seed;
        for (int i = 0; i < length; i++) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            bytes[i] = (byte) (state >>> 56);
        }
        return bytes;
    }

    @Test
    void matchesThePublishedCheckValues() {
        assertEquals(@@CHECK@@L, @@Name@@.of(ascii("123456789")));
        assertEquals(@@CHECK_EMPTY@@L, @@Name@@.of(new byte[0]));
        assertEquals(@@CHECK_TEXT@@L, @@Name@@.of(ascii("The quick brown fox jumps over the lazy dog")));
    }

    @Test
    void piecesGiveTheChecksumOfTheWhole() {
        byte[] bytes = noise(4096, @@SEED@@L);
        long whole = @@Name@@.of(bytes);
        for (int cut = 0; cut <= bytes.length; cut += 97) {
            @@Name@@ checksum = new @@Name@@().update(bytes, 0, cut);
            for (int i = cut; i < bytes.length; i++) {
                checksum.update(bytes[i]);
            }
            assertEquals(whole, checksum.value());
            assertEquals(whole, checksum.reset().update(bytes).value());
        }
        assertEquals(@@Name@@.of(bytes, 10, 20), @@Name@@.of(java.util.Arrays.copyOfRange(bytes, 10, 30)));
        assertThrows(IndexOutOfBoundsException.class, () -> @@Name@@.of(bytes, 4090, 10));
    }

    @Test
    void theTrailerDetectsEveryFlippedBit() {
        for (int round = 0; round < 60; round++) {
            byte[] framed = @@Name@@Trailer.append(noise(1 + round * 3, round));
            assertTrue(@@Name@@Trailer.verify(framed));
            for (int bit = 0; bit < framed.length * 8; bit++) {
                framed[bit / 8] ^= (byte) (1 << bit % 8);
                assertFalse(@@Name@@Trailer.verify(framed), "bit " + bit);
                framed[bit / 8] ^= (byte) (1 << bit % 8);
            }
        }
    }

    @Test
    void stripsTheTrailer() {
        byte[] message = ascii("kestrel");
        byte[] framed = @@Name@@Trailer.append(message);
        assertEquals(message.length + @@Name@@.WIDTH / 8, framed.length);
        assertArrayEquals(message, @@Name@@Trailer.strip(framed));
        framed[0]++;
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Trailer.strip(framed));
        assertFalse(@@Name@@Trailer.verify(new byte[0]));
    }
}
