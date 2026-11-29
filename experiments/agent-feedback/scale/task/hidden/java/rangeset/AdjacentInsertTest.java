package kestrel.rangeset.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.range.Range;
import kestrel.rangeset.RangeSet;
import kestrel.rangeset.RangeSetBuilder;
import org.junit.jupiter.api.Test;

class AdjacentInsertTest {

    @Test
    void mergesARangeThatEndsWhereAnotherStarts() {
        RangeSet set = RangeSet.of(Range.of(5, 10)).add(Range.of(0, 5));
        assertEquals(List.of(Range.of(0, 10)), set.ranges());
        assertEquals(1, set.size());
        assertTrue(set.encloses(Range.of(2, 8)));
    }

    @Test
    void mergesARangeThatFillsAGapExactly() {
        RangeSet set = new RangeSetBuilder().add(0, 5).add(10, 15).add(5, 10).build();
        assertEquals(List.of(Range.of(0, 15)), set.ranges());
        assertTrue(set.encloses(Range.of(0, 15)));
    }

    @Test
    void theOrderOfAdditionsDoesNotShow() {
        RangeSet ascending = RangeSet.of(Range.of(0, 5), Range.of(5, 10), Range.of(10, 15));
        RangeSet descending = RangeSet.of(Range.of(10, 15), Range.of(5, 10), Range.of(0, 5));
        assertEquals(ascending, descending);
        assertEquals(ascending.hashCode(), descending.hashCode());
        assertEquals("{[0,15)}", descending.toString());
    }

    @Test
    void unionsOfSetsThatMeetAreOneRange() {
        RangeSet later = RangeSet.of(Range.of(20, 30), Range.of(40, 50));
        RangeSet earlier = RangeSet.of(Range.of(10, 20));
        assertEquals(List.of(Range.of(10, 30), Range.of(40, 50)), later.union(earlier).ranges());
        assertEquals(List.of(Range.of(10, 30), Range.of(40, 50)), earlier.union(later).ranges());
    }

    @Test
    void noTwoRangesTouchAfterAnyAdditionsAndRemovals() {
        RangeSet set = RangeSet.empty();
        long state = 7;
        for (int step = 0; step < 5000; step++) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            Range range = Range.ofLength((state >>> 33) % 120, (state >>> 20) % 9);
            set = (state >>> 60) % 4 != 0 ? set.add(range) : set.remove(range);
            for (int index = 1; index < set.size(); index++) {
                assertTrue(set.get(index - 1).end() < set.get(index).start(), "after step " + step + ": " + set);
            }
        }
    }
}
