package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import @@PKG@@.@@Name@@Fingerprint;
import @@PKG@@.@@Name@@Hash;
import @@PKG@@.@@Name@@Hasher;
import org.junit.jupiter.api.Test;

class @@Name@@HashTest {

    /** Each row: a text and the fingerprint of its hash. */
    private static final String[][] VECTORS = {
@@VECTOR_ROWS@@
    };

    @Test
    void hashesTheKnownVectors() {
        for (String[] vector : VECTORS) {
            assertEquals(vector[1], @@Name@@Fingerprint.of(vector[0]), vector[0]);
            assertEquals(@@Name@@Hash.hash(vector[0]), @@Name@@Fingerprint.parse(vector[1]));
        }
    }

    @Test
    void piecesGiveTheHashOfTheWhole() {
        byte[] bytes = "The quick brown fox jumps over the lazy dog".getBytes(StandardCharsets.UTF_8);
        @@Name@@Hasher hasher = new @@Name@@Hasher();
        for (byte value : bytes) {
            hasher.update(value);
        }
        assertEquals(@@Name@@Hash.hash(bytes), hasher.value());
        assertEquals(@@Name@@Hash.hash(bytes), new @@Name@@Hasher().update(bytes).value());
    }

    @Test
    void distinctKeysRarelyCollide() {
        Set<Long> hashes = new HashSet<>();
        for (int key = 0; key < 20000; key++) {
            hashes.add(@@Name@@Hash.hash("key-" + key));
        }
        assertEquals(@@DISTINCT@@, hashes.size());
    }

    @Test
    void spreadsKeysOverBuckets() {
        int[] counts = new int[61];
        for (int key = 0; key < 20000; key++) {
            counts[@@Name@@Hash.bucket(@@Name@@Hash.hash("user/" + key + "/profile"), 61)]++;
        }
        int least = Integer.MAX_VALUE;
        int most = 0;
        for (int count : counts) {
            least = Math.min(least, count);
            most = Math.max(most, count);
        }
        assertEquals(@@LEAST@@, least);
        assertEquals(@@MOST@@, most);
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Hash.bucket(1, 0));
    }

    @Test
    void fingerprintsReadBack() {
        long mask = @@Name@@Hash.BITS == 64 ? -1L : (1L << @@Name@@Hash.BITS) - 1;
        long value = 1;
        for (int round = 0; round < 2000; round++) {
            value = value * 6364136223846793005L + round & mask;
            assertEquals(value, @@Name@@Fingerprint.parse(@@Name@@Fingerprint.format(value)));
        }
        assertEquals(@@Name@@Fingerprint.LENGTH, @@Name@@Fingerprint.of("").length());
        assertTrue(@@Name@@Fingerprint.of("a").chars().allMatch(c -> Character.digit(c, 16) >= 0));
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Fingerprint.parse("12"));
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Fingerprint.parse("g".repeat(@@Name@@Fingerprint.LENGTH)));
    }
}
