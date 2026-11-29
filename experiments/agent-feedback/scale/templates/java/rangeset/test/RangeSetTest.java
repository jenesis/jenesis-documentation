package kestrel.rangeset.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.NoSuchElementException;
import kestrel.range.Range;
import kestrel.rangeset.RangeSet;
import kestrel.rangeset.RangeSetBuilder;
import kestrel.rangeset.RangeSets;
import org.junit.jupiter.api.Test;

class RangeSetTest {

    @Test
    void keepsDisjointRangesApartAndInOrder() {
        RangeSet set = RangeSet.of(Range.of(20, 30), Range.of(0, 5), Range.of(8, 12));
        assertEquals(List.of(Range.of(0, 5), Range.of(8, 12), Range.of(20, 30)), set.ranges());
        assertEquals(19, set.totalLength());
        assertEquals(Range.of(0, 30), set.span());
        assertThrows(NoSuchElementException.class, () -> RangeSet.empty().span());
    }

    @Test
    void mergesOverlappingRanges() {
        RangeSet set = RangeSet.of(Range.of(0, 5), Range.of(10, 15), Range.of(20, 25));
        assertEquals(List.of(Range.of(0, 5), Range.of(8, 17), Range.of(20, 25)), set.add(Range.of(8, 17)).ranges());
        assertEquals(List.of(Range.of(0, 25)), set.add(Range.of(3, 22)).ranges());
        assertEquals(List.of(Range.of(-5, 30)), set.add(Range.of(-5, 30)).ranges());
        assertEquals(set, set.add(Range.of(11, 14)));
        assertEquals(set, set.add(Range.of(7, 7)));
    }

    @Test
    void mergesARangeThatContinuesTheLast() {
        RangeSet set = new RangeSetBuilder().add(0, 5).add(5, 10).add(10, 12).build();
        assertEquals(List.of(Range.of(0, 12)), set.ranges());
        assertEquals(1, set.size());
    }

    @Test
    void removesFromTheMiddleAndTheEdges() {
        RangeSet set = RangeSet.of(Range.of(0, 10), Range.of(20, 30));
        assertEquals(List.of(Range.of(0, 3), Range.of(6, 10), Range.of(20, 30)), set.remove(Range.of(3, 6)).ranges());
        assertEquals(List.of(Range.of(0, 8), Range.of(25, 30)), set.remove(Range.of(8, 25)).ranges());
        assertEquals(List.of(Range.of(20, 30)), set.remove(Range.of(0, 10)).ranges());
        assertEquals(set, set.remove(Range.of(10, 20)));
        assertTrue(set.remove(Range.of(-1, 31)).isEmpty());
    }

    @Test
    void answersMembership() {
        RangeSet set = RangeSet.of(Range.of(0, 10), Range.of(20, 30));
        assertTrue(set.contains(0));
        assertFalse(set.contains(10));
        assertTrue(set.contains(29));
        assertTrue(set.encloses(Range.of(2, 10)));
        assertFalse(set.encloses(Range.of(5, 25)));
        assertTrue(set.intersects(Range.of(5, 25)));
        assertFalse(set.intersects(Range.of(10, 20)));
        assertTrue(set.intersects(Range.of(29, 40)));
    }

    @Test
    void combinesSets() {
        RangeSet first = RangeSet.of(Range.of(0, 10), Range.of(20, 30));
        RangeSet second = RangeSet.of(Range.of(5, 22), Range.of(40, 50));
        assertEquals(List.of(Range.of(0, 30), Range.of(40, 50)), first.union(second).ranges());
        assertEquals(List.of(Range.of(5, 10), Range.of(20, 22)), first.intersection(second).ranges());
        assertEquals(List.of(Range.of(0, 5), Range.of(22, 30)), first.difference(second).ranges());
        assertEquals(List.of(Range.of(10, 20), Range.of(30, 35)), first.complement(Range.of(0, 35)).ranges());
        assertEquals(first.union(second), RangeSets.unionAll(List.of(first, second)));
        assertEquals(first.intersection(second), RangeSets.intersectionAll(List.of(first, second)));
    }

    @Test
    void measuresAndSearches() {
        RangeSet set = RangeSet.of(Range.of(0, 10), Range.of(20, 50));
        assertEquals(0.8, RangeSets.coverage(set, Range.of(0, 50)), 1e-12);
        assertEquals(Range.of(20, 35), RangeSets.firstFit(set, 15).orElseThrow());
        assertTrue(RangeSets.firstFit(set, 31).isEmpty());
        assertEquals(Range.of(20, 50), RangeSets.longest(set).orElseThrow());
    }

    @Test
    void agreesWithAModelOfSingleValues() {
        boolean[] model = new boolean[240];
        RangeSet set = RangeSet.empty();
        long state = 42;
        for (int step = 0; step < 4000; step++) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            int start = (int) ((state >>> 33) % 230);
            int length = (int) ((state >>> 20) % 11);
            boolean add = (state >>> 60) % 3 != 0;
            Range range = Range.ofLength(start, length);
            set = add ? set.add(range) : set.remove(range);
            for (int value = start; value < start + length; value++) {
                model[value] = add;
            }
            if (step % 16 == 0) {
                long total = 0;
                for (int value = 0; value < model.length; value++) {
                    assertEquals(model[value], set.contains(value), "value " + value + " after step " + step);
                    total += model[value] ? 1 : 0;
                }
                assertEquals(total, set.totalLength());
                assertEquals(total, model.length - set.complement(Range.of(0, model.length)).totalLength());
            }
        }
    }
}
