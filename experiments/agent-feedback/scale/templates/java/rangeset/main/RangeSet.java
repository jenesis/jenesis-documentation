package kestrel.rangeset;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import kestrel.range.Range;

/**
 * An immutable set of longs, held as the ranges that make it up. The ranges are kept in canonical form: in
 * ascending order, without an empty one, and no two of them overlap or touch, so that a set of values has exactly
 * one representation.
 */
public final class RangeSet implements Iterable<Range> {

    private static final RangeSet EMPTY = new RangeSet(new long[0], new long[0]);

    private final long[] starts;
    private final long[] ends;

    private RangeSet(long[] starts, long[] ends) {
        this.starts = starts;
        this.ends = ends;
    }

    public static RangeSet empty() {
        return EMPTY;
    }

    public static RangeSet of(Range... ranges) {
        return copyOf(Arrays.asList(ranges));
    }

    public static RangeSet copyOf(Collection<Range> ranges) {
        RangeSet set = EMPTY;
        for (Range range : ranges) {
            set = set.add(range);
        }
        return set;
    }

    /** The number of ranges the set is made of. */
    public int size() {
        return starts.length;
    }

    public boolean isEmpty() {
        return starts.length == 0;
    }

    public Range get(int index) {
        return new Range(starts[index], ends[index]);
    }

    public List<Range> ranges() {
        List<Range> ranges = new ArrayList<>(starts.length);
        for (int i = 0; i < starts.length; i++) {
            ranges.add(new Range(starts[i], ends[i]));
        }
        return ranges;
    }

    /** The number of values in the set. */
    public long totalLength() {
        long total = 0;
        for (int i = 0; i < starts.length; i++) {
            total += ends[i] - starts[i];
        }
        return total;
    }

    /** The smallest range that encloses the set. */
    public Range span() {
        if (isEmpty()) {
            throw new NoSuchElementException("An empty set spans nothing");
        }
        return new Range(starts[0], ends[ends.length - 1]);
    }

    public boolean contains(long value) {
        int index = Bounds.upper(starts, value) - 1;
        return index >= 0 && value < ends[index];
    }

    /** Whether every value of the range is in the set. */
    public boolean encloses(Range range) {
        if (range.isEmpty()) {
            return true;
        }
        int index = Bounds.upper(starts, range.start()) - 1;
        return index >= 0 && range.end() <= ends[index];
    }

    /** Whether any value of the range is in the set. */
    public boolean intersects(Range range) {
        if (range.isEmpty()) {
            return false;
        }
        int index = Bounds.upper(ends, range.start());
        return index < starts.length && starts[index] < range.end();
    }

    /** The set with every value of the range added. */
    public RangeSet add(Range range) {
        if (range.isEmpty()) {
            return this;
        }
        int from = Bounds.lower(ends, range.start());
        int to = Bounds.@@ADD_BOUND@@(starts, range.end());
        long start = range.start();
        long end = range.end();
        if (from < to) {
            start = Math.min(start, starts[from]);
            end = Math.max(end, ends[to - 1]);
        }
        return splice(from, to, new long[] {start}, new long[] {end});
    }

    /** The set without any value of the range. */
    public RangeSet remove(Range range) {
        if (range.isEmpty()) {
            return this;
        }
        int from = Bounds.upper(ends, range.start());
        int to = Bounds.lower(starts, range.end());
        if (from >= to) {
            return this;
        }
        boolean before = starts[from] < range.start();
        boolean after = range.end() < ends[to - 1];
        long[] newStarts = new long[(before ? 1 : 0) + (after ? 1 : 0)];
        long[] newEnds = new long[newStarts.length];
        int index = 0;
        if (before) {
            newStarts[index] = starts[from];
            newEnds[index++] = range.start();
        }
        if (after) {
            newStarts[index] = range.end();
            newEnds[index] = ends[to - 1];
        }
        return splice(from, to, newStarts, newEnds);
    }

    public RangeSet union(RangeSet other) {
        if (isEmpty()) {
            return other;
        }
        if (other.isEmpty()) {
            return this;
        }
        long[] newStarts = new long[starts.length + other.starts.length];
        long[] newEnds = new long[newStarts.length];
        int count = 0;
        int i = 0;
        int j = 0;
        while (i < starts.length || j < other.starts.length) {
            boolean mine = j == other.starts.length || i < starts.length && starts[i] <= other.starts[j];
            long start = mine ? starts[i] : other.starts[j];
            long end = mine ? ends[i++] : other.ends[j++];
            if (count > 0 && start @@UNION_COMPARE@@ newEnds[count - 1]) {
                newEnds[count - 1] = Math.max(newEnds[count - 1], end);
            } else {
                newStarts[count] = start;
                newEnds[count++] = end;
            }
        }
        return new RangeSet(Arrays.copyOf(newStarts, count), Arrays.copyOf(newEnds, count));
    }

    public RangeSet intersection(RangeSet other) {
        long[] newStarts = new long[starts.length + other.starts.length];
        long[] newEnds = new long[newStarts.length];
        int count = 0;
        int i = 0;
        int j = 0;
        while (i < starts.length && j < other.starts.length) {
            long from = Math.max(starts[i], other.starts[j]);
            long to = Math.min(ends[i], other.ends[j]);
            if (from < to) {
                newStarts[count] = from;
                newEnds[count++] = to;
            }
            if (ends[i] < other.ends[j]) {
                i++;
            } else {
                j++;
            }
        }
        return count == 0 ? EMPTY : new RangeSet(Arrays.copyOf(newStarts, count), Arrays.copyOf(newEnds, count));
    }

    /** The set without any value of the other set. */
    public RangeSet difference(RangeSet other) {
        RangeSet result = this;
        for (int i = 0; i < other.starts.length; i++) {
            result = result.remove(other.get(i));
        }
        return result;
    }

    /** The values of the window that are not in the set. */
    public RangeSet complement(Range window) {
        long[] newStarts = new long[starts.length + 1];
        long[] newEnds = new long[newStarts.length];
        int count = 0;
        long cursor = window.start();
        for (int i = Bounds.upper(ends, window.start()); i < starts.length && starts[i] < window.end(); i++) {
            if (cursor < starts[i]) {
                newStarts[count] = cursor;
                newEnds[count++] = starts[i];
            }
            cursor = Math.max(cursor, ends[i]);
        }
        if (cursor < window.end()) {
            newStarts[count] = cursor;
            newEnds[count++] = window.end();
        }
        return count == 0 ? EMPTY : new RangeSet(Arrays.copyOf(newStarts, count), Arrays.copyOf(newEnds, count));
    }

    @Override
    public Iterator<Range> iterator() {
        return ranges().iterator();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof RangeSet set && Arrays.equals(starts, set.starts) && Arrays.equals(ends, set.ends);
    }

    @Override
    public int hashCode() {
        return 31 * Arrays.hashCode(starts) + Arrays.hashCode(ends);
    }

    @Override
    public String toString() {
        StringBuilder text = new StringBuilder("{");
        for (int i = 0; i < starts.length; i++) {
            if (i > 0) {
                text.append(", ");
            }
            text.append('[').append(starts[i]).append(',').append(ends[i]).append(')');
        }
        return text.append('}').toString();
    }

    /** Replaces the ranges from {@code from} up to, but not including, {@code to} by the ranges given. */
    private RangeSet splice(int from, int to, long[] newStarts, long[] newEnds) {
        int size = starts.length - (to - from) + newStarts.length;
        if (size == 0) {
            return EMPTY;
        }
        long[] resultStarts = new long[size];
        long[] resultEnds = new long[size];
        System.arraycopy(starts, 0, resultStarts, 0, from);
        System.arraycopy(ends, 0, resultEnds, 0, from);
        System.arraycopy(newStarts, 0, resultStarts, from, newStarts.length);
        System.arraycopy(newEnds, 0, resultEnds, from, newEnds.length);
        System.arraycopy(starts, to, resultStarts, from + newStarts.length, starts.length - to);
        System.arraycopy(ends, to, resultEnds, from + newStarts.length, ends.length - to);
        return new RangeSet(resultStarts, resultEnds);
    }
}
