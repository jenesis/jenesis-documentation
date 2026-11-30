package kestrel.rangeset.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.range.Range;
import kestrel.rangeset.RangeSet;
import kestrel.rangeset.RangeSets;
import org.junit.jupiter.api.Test;

class ComplementWindowTest {

    @Test
    void aRangeThatBeginsBeforeTheWindowIsNotInItsComplement() {
        RangeSet set = RangeSet.of(Range.of(0, 30));
        assertEquals(List.of(Range.of(30, 50)), set.complement(Range.of(10, 50)).ranges());
        assertEquals(20, set.complement(Range.of(10, 50)).totalLength());
    }

    @Test
    void aWindowInsideARangeHasAnEmptyComplement() {
        RangeSet set = RangeSet.of(Range.of(0, 100), Range.of(200, 300));
        assertTrue(set.complement(Range.of(10, 50)).isEmpty());
        assertTrue(set.complement(Range.of(0, 100)).isEmpty());
        assertEquals(List.of(Range.of(100, 150)), set.complement(Range.of(99, 150)).ranges());
    }

    @Test
    void theRangesAfterTheFirstAreCutOutAsBefore() {
        RangeSet set = RangeSet.of(Range.of(0, 30), Range.of(40, 60), Range.of(90, 120));
        assertEquals(List.of(Range.of(30, 40), Range.of(60, 90)), set.complement(Range.of(20, 100)).ranges());
        assertEquals(List.of(Range.of(60, 90)), set.complement(Range.of(41, 90)).ranges());
        assertEquals(List.of(Range.of(30, 40), Range.of(60, 90), Range.of(120, 130)), set.complement(Range.of(30, 130)).ranges());
    }

    @Test
    void coverageCountsARangeThatBeginsBeforeTheWindow() {
        RangeSet set = RangeSet.of(Range.of(0, 30));
        assertEquals(0.5, RangeSets.coverage(set, Range.of(20, 40)), 1e-12);
        assertEquals(1.0, RangeSets.coverage(set, Range.of(5, 25)), 1e-12);
    }

    @Test
    void theComplementAgreesWithCountingEveryValue() {
        RangeSet set = RangeSet.of(Range.of(3, 9), Range.of(12, 13), Range.of(20, 31), Range.of(33, 40));
        for (int from = 0; from < 45; from++) {
            for (int to = from; to < 45; to++) {
                RangeSet complement = set.complement(Range.of(from, to));
                long expected = 0;
                for (int value = from; value < to; value++) {
                    boolean held = set.contains(value);
                    assertEquals(!held, complement.contains(value), "Value " + value + " of the window " + from + " to " + to);
                    expected += held ? 0 : 1;
                }
                assertEquals(expected, complement.totalLength());
            }
        }
    }
}
