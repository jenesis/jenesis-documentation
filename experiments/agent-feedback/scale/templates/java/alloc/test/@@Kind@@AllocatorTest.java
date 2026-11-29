package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import @@PKG@@.@@Kind@@Allocator;
import @@PKG@@.@@Kind@@ExhaustedException;
import @@PKG@@.@@Kind@@Usage;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class @@Kind@@AllocatorTest {

    private static final long FIRST = @@Kind@@Allocator.FIRST;
    private static final long LIMIT = @@Kind@@Allocator.LIMIT;
    private static final long STEP = @@Kind@@Allocator.ALIGNMENT;
    private static final long ALIGNED = Math.ceilDiv(FIRST, STEP) * STEP;

    @Test
    void handsOutTheLowestRunFirst() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        assertEquals(Range.ofLength(ALIGNED, 3), allocator.allocate(3));
        Range second = allocator.allocate(STEP);
        assertEquals(Math.ceilDiv(ALIGNED + 3, STEP) * STEP, second.start());
        assertTrue(allocator.isAllocated(ALIGNED + 2));
        assertFalse(allocator.isAllocated(second.end()));
        assertEquals(3 + STEP, allocator.used());
        assertEquals(LIMIT - FIRST - 3 - STEP, allocator.available());
        assertThrows(IllegalArgumentException.class, () -> allocator.allocate(0));
    }

    @Test
    void reusesWhatWasReleased() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        Range first = allocator.allocate(4 * STEP);
        Range second = allocator.allocate(4 * STEP);
        allocator.release(first);
        assertFalse(allocator.isAllocated(first.start()));
        assertEquals(Range.ofLength(first.start(), 2 * STEP), allocator.allocate(2 * STEP));
        assertEquals(second.end(), allocator.allocate(3 * STEP).start());
        assertEquals(9 * STEP, allocator.used());
    }

    @Test
    void reservesANamedRunOnlyWhereItIsFree() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        Range run = Range.ofLength(ALIGNED + 10 * STEP, 5);
        assertTrue(allocator.reserve(run));
        assertFalse(allocator.reserve(Range.ofLength(run.start() + 4, 3)));
        assertFalse(allocator.reserve(Range.of(LIMIT - 1, LIMIT + 1)));
        assertEquals(5, allocator.used());
    }

    @Test
    void failsWhereNoRunIsLongEnough() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        @@Kind@@ExhaustedException exhausted =
                assertThrows(@@Kind@@ExhaustedException.class, () -> allocator.allocate(LIMIT - FIRST + 1));
        assertEquals(LIMIT - FIRST + 1, exhausted.requested());
        assertEquals(0, allocator.used());
    }

    @Test
    void summarisesItsUsage() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        assertEquals(new @@Kind@@Usage(0, LIMIT - FIRST, 1, LIMIT - FIRST), allocator.usage());
        assertEquals(0.0, allocator.usage().fragmentation(), 0.0);
        allocator.reserve(Range.ofLength(ALIGNED + 20 * STEP, STEP));
        @@Kind@@Usage usage = allocator.usage();
        assertEquals(2, usage.freeRuns());
        assertEquals(STEP, usage.used());
        assertTrue(usage.fragmentation() > 0 && usage.fragmentation() < 1);
    }

    @Test
    void survivesChurn() {
        @@Kind@@Allocator allocator = new @@Kind@@Allocator();
        List<Range> held = new ArrayList<>();
        long state = @@SEED@@L;
        long expected = 0;
        for (int step = 0; step < 3000; step++) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            if (held.size() < 40 || (state >>> 62) != 0) {
                Range run = allocator.allocate(1 + (state >>> 40) % 24);
                for (Range other : held) {
                    assertFalse(run.overlaps(other), () -> run + " was handed out twice");
                }
                assertEquals(0, run.start() % STEP);
                held.add(run);
                expected += run.length();
            } else {
                Range run = held.remove((int) ((state >>> 20) % held.size()));
                allocator.release(run);
                expected -= run.length();
            }
            if (held.size() > 120) {
                Range run = held.remove(0);
                allocator.release(run);
                expected -= run.length();
            }
            assertEquals(expected, allocator.used());
        }
        assertEquals(LIMIT - FIRST - expected, allocator.available());
    }
}
