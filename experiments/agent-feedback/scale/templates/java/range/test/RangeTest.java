package kestrel.range.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import kestrel.range.Range;
import kestrel.range.RangeFormat;
import kestrel.range.Ranges;
import org.junit.jupiter.api.Test;

class RangeTest {

    @Test
    void holdsItsStartButNotItsEnd() {
        Range range = Range.of(3, 9);
        assertTrue(range.contains(3));
        assertTrue(range.contains(8));
        assertFalse(range.contains(9));
        assertEquals(6, range.length());
        assertEquals(Range.of(3, 9), Range.ofLength(3, 6));
        assertThrows(IllegalArgumentException.class, () -> Range.of(9, 3));
    }

    @Test
    void tellsOverlappingFromTouching() {
        assertTrue(Range.of(0, 5).overlaps(Range.of(4, 8)));
        assertFalse(Range.of(0, 5).overlaps(Range.of(5, 8)));
        assertTrue(Range.of(0, 5).touches(Range.of(5, 8)));
        assertTrue(Range.of(5, 8).touches(Range.of(0, 5)));
        assertFalse(Range.of(0, 5).touches(Range.of(6, 8)));
        assertFalse(Range.of(0, 5).overlaps(Range.of(2, 2)));
    }

    @Test
    void intersectsAndSpans() {
        assertEquals(Range.of(4, 5), Range.of(0, 5).intersection(Range.of(4, 8)));
        assertTrue(Range.of(0, 5).intersection(Range.of(7, 8)).isEmpty());
        assertEquals(Range.of(0, 8), Range.of(0, 5).span(Range.of(7, 8)));
        assertTrue(Range.of(0, 8).encloses(Range.of(7, 8)));
        assertFalse(Range.of(0, 8).encloses(Range.of(7, 9)));
        assertEquals(Range.of(10, 15), Range.of(0, 5).shift(10));
    }

    @Test
    void agreesWithACheckOfEveryValue() {
        for (long a = 0; a < 12; a++) {
            for (long b = a; b < 12; b++) {
                for (long c = 0; c < 12; c++) {
                    for (long d = c; d < 12; d++) {
                        Range first = Range.of(a, b);
                        Range second = Range.of(c, d);
                        boolean shared = false;
                        for (long value = 0; value < 12; value++) {
                            shared |= first.contains(value) && second.contains(value);
                            assertEquals(first.contains(value) && second.contains(value),
                                    first.intersection(second).contains(value));
                        }
                        assertEquals(shared, first.overlaps(second));
                    }
                }
            }
        }
    }

    @Test
    void splitsSortsAndMeasures() {
        assertEquals(List.of(Range.of(0, 4), Range.of(4, 8), Range.of(8, 10)), Ranges.split(Range.of(0, 10), 4));
        assertEquals(List.of(Range.of(1, 2), Range.of(1, 3), Range.of(2, 3)),
                Ranges.sorted(List.of(Range.of(2, 3), Range.of(1, 3), Range.of(1, 2))));
        assertEquals(Range.of(1, 9), Ranges.span(List.of(Range.of(4, 9), Range.of(5, 5), Range.of(1, 2))).orElseThrow());
        assertTrue(Ranges.span(List.of(Range.of(5, 5))).isEmpty());
        assertEquals(Range.of(5, 7), Ranges.gap(Range.of(7, 9), Range.of(0, 5)));
        assertTrue(Ranges.gap(Range.of(0, 5), Range.of(5, 9)).isEmpty());
        assertTrue(Ranges.anyOverlap(List.of(Range.of(0, 5), Range.of(8, 9), Range.of(4, 6))));
        assertFalse(Ranges.anyOverlap(List.of(Range.of(0, 5), Range.of(8, 9), Range.of(5, 8))));
    }

    @Test
    void readsAndWritesText() {
        assertEquals(Range.of(3, 9), RangeFormat.parse("[3,9)"));
        assertEquals(Range.of(-3, 1000), RangeFormat.parse(" -3..1_000 "));
        assertEquals("3..9", RangeFormat.format(Range.of(3, 9)));
        assertThrows(IllegalArgumentException.class, () -> RangeFormat.parse("3-9"));
        assertThrows(IllegalArgumentException.class, () -> RangeFormat.parse("[3,x)"));
        List<Range> ranges = new ArrayList<>();
        for (long start = -500; start < 500; start += 3) {
            ranges.add(Range.of(start, start + start * start % 17));
        }
        assertEquals(ranges, RangeFormat.parseAll(RangeFormat.formatAll(ranges)));
    }
}
