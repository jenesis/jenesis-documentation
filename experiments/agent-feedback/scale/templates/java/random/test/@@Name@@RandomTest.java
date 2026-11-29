package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import @@PKG@@.@@Name@@Jump;
import @@PKG@@.@@Name@@Random;
import @@PKG@@.@@Name@@Shuffle;
import org.junit.jupiter.api.Test;

class @@Name@@RandomTest {

    @Test
    void yieldsTheKnownSequence() {
        @@Name@@Random random = new @@Name@@Random(@@SEED@@L);
        int[] expected = {@@FIRST_INTS@@};
        for (int value : expected) {
            assertEquals(value, random.next(32));
        }
        @@Name@@Random bounded = new @@Name@@Random(@@SEED@@L);
        int[] dice = {@@FIRST_DICE@@};
        for (int value : dice) {
            assertEquals(value, bounded.nextInt(6));
        }
    }

    @Test
    void staysWithinItsBounds() {
        @@Name@@Random random = new @@Name@@Random(7);
        long sum = 0;
        for (int round = 0; round < 30000; round++) {
            int bound = 1 + round % 1000;
            int value = random.nextInt(bound);
            assertTrue(value >= 0 && value < bound);
            double fraction = random.nextDouble();
            assertTrue(fraction >= 0.0 && fraction < 1.0);
            sum += random.nextInt(100);
        }
        assertEquals(@@SUM@@L, sum);
        assertThrows(IllegalArgumentException.class, () -> random.nextInt(0));
        assertThrows(IllegalArgumentException.class, () -> random.next(33));
    }

    @Test
    void jumpsAheadToTheSameState() {
        for (long steps : new long[] {0, 1, 2, 3, 64, 1000, 12345}) {
            @@Name@@Random walked = new @@Name@@Random(99);
            for (long step = 0; step < steps; step++) {
                walked.next(@@OUT_BITS@@);
            }
            @@Name@@Random jumped = new @@Name@@Random(99);
            @@Name@@Jump.skip(jumped, steps);
            assertEquals(walked.state(), jumped.state(), steps + " steps");
        }
        @@Name@@Random origin = new @@Name@@Random(5);
        @@Name@@Random fork = @@Name@@Jump.fork(origin, 1_000_003);
        assertEquals(5, origin.state());
        assertTrue(fork.state() != origin.state());
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Jump.skip(origin, -1));
    }

    @Test
    void shufflesIntoAPermutation() {
        @@Name@@Random random = new @@Name@@Random(2024);
        for (int size = 0; size < 300; size++) {
            int[] permutation = @@Name@@Shuffle.permutation(size, random);
            boolean[] seen = new boolean[size];
            for (int value : permutation) {
                assertTrue(!seen[value]);
                seen[value] = true;
            }
        }
        assertArrayEquals(new int[] {@@PERMUTATION@@}, @@Name@@Shuffle.permutation(10, new @@Name@@Random(@@SEED@@L)));
    }

    @Test
    void choosesDistinctNumbersInOrder() {
        @@Name@@Random random = new @@Name@@Random(11);
        int[] counts = new int[20];
        for (int round = 0; round < 4000; round++) {
            int[] chosen = @@Name@@Shuffle.choose(20, 5, random);
            assertEquals(5, chosen.length);
            for (int i = 0; i < chosen.length; i++) {
                assertTrue(i == 0 || chosen[i - 1] < chosen[i]);
                counts[chosen[i]]++;
            }
        }
        for (int count : counts) {
            assertTrue(count > 800 && count < 1200, "One number was chosen " + count + " times");
        }
        assertEquals(20, @@Name@@Shuffle.choose(20, 20, random).length);
        assertThrows(IllegalArgumentException.class, () -> @@Name@@Shuffle.choose(3, 4, random));
    }
}
