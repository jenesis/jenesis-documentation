package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import @@PKG@@.@@Name@@BloomFilter;
import @@PKG@@.@@Name@@BloomSizing;
import org.junit.jupiter.api.Test;

class @@Name@@BloomFilterTest {

    @Test
    void neverDeniesAKeyItHolds() {
        @@Name@@BloomFilter filter = @@Name@@BloomFilter.forKeys(5000, 0.01);
        for (int key = 0; key < 5000; key++) {
            filter.add("member-" + key);
        }
        for (int key = 0; key < 5000; key++) {
            assertTrue(filter.mightContain("member-" + key));
        }
        assertEquals(@@SET_BITS@@, filter.setBits());
        assertEquals(@@ADDED@@, filter.added());
    }

    @Test
    void rarelyTakesAStrangerForAMember() {
        @@Name@@BloomFilter filter = @@Name@@BloomFilter.forKeys(5000, 0.01);
        for (int key = 0; key < 5000; key++) {
            filter.add("member-" + key);
        }
        int mistaken = 0;
        for (int key = 0; key < 20000; key++) {
            mistaken += filter.mightContain("stranger-" + key) ? 1 : 0;
        }
        assertEquals(@@MISTAKEN@@, mistaken);
    }

    @Test
    void sizesItselfForTheKeys() {
        assertEquals(47926, @@Name@@BloomSizing.bits(5000, 0.01));
        assertEquals(7, @@Name@@BloomSizing.hashes(5000, 47926));
        assertEquals(0.01, @@Name@@BloomSizing.falsePositives(5000, 47926, 7), 0.0005);
        @@Name@@BloomFilter filter = @@Name@@BloomFilter.forKeys(5000, 0.01);
        assertEquals(47926, filter.bits());
        assertEquals(7, filter.hashes());
        assertThrows(IllegalArgumentException.class, () -> @@Name@@BloomSizing.bits(0, 0.01));
        assertThrows(IllegalArgumentException.class, () -> @@Name@@BloomSizing.bits(10, 1.0));
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@BloomFilter(64, 0));
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@BloomFilter(0, 1));
    }

    @Test
    void addingTwiceChangesNothing() {
        @@Name@@BloomFilter filter = new @@Name@@BloomFilter(4096, 3);
        assertTrue(filter.add("kestrel"));
        assertFalse(filter.add("kestrel"));
        assertEquals(1, filter.added());
        assertTrue(filter.setBits() <= 3);
    }

    @Test
    void mergesFiltersOfOneShape() {
        @@Name@@BloomFilter first = new @@Name@@BloomFilter(8192, 4);
        @@Name@@BloomFilter second = new @@Name@@BloomFilter(8192, 4);
        for (int key = 0; key < 300; key++) {
            (key % 2 == 0 ? first : second).add("key-" + key);
        }
        first.merge(second);
        for (int key = 0; key < 300; key++) {
            assertTrue(first.mightContain("key-" + key));
        }
        assertThrows(IllegalArgumentException.class, () -> first.merge(new @@Name@@BloomFilter(8192, 5)));
    }
}
