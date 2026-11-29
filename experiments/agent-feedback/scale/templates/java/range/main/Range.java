package kestrel.range;

/** A half-open interval of longs: every value from {@code start} up to, but not including, {@code end}. */
public record Range(long start, long end) implements Comparable<Range> {

    public Range {
        if (end < start) {
            throw new IllegalArgumentException("A range cannot end before it starts: " + start + ".." + end);
        }
    }

    public static Range of(long start, long end) {
        return new Range(start, end);
    }

    public static Range ofLength(long start, long length) {
        return new Range(start, Math.addExact(start, length));
    }

    public boolean isEmpty() {
        return start == end;
    }

    public long length() {
        return end - start;
    }

    public boolean contains(long value) {
        return start <= value && value < end;
    }

    /** Whether every value of {@code other} is a value of this range. An empty range is enclosed by any range. */
    public boolean encloses(Range other) {
        return other.isEmpty() || start <= other.start && other.end <= end;
    }

    /** Whether the two ranges share a value. */
    public boolean overlaps(Range other) {
        return !isEmpty() && !other.isEmpty() && start < other.end && other.start < end;
    }

    /** Whether the two ranges share a value or meet end to start, so that together they form one range. */
    public boolean touches(Range other) {
        return start <= other.end && other.start <= end;
    }

    /** The values both ranges hold; an empty range where they hold none. */
    public Range intersection(Range other) {
        long from = Math.max(start, other.start);
        long to = Math.min(end, other.end);
        return to <= from ? new Range(from, from) : new Range(from, to);
    }

    /** The smallest range that encloses both. */
    public Range span(Range other) {
        return new Range(Math.min(start, other.start), Math.max(end, other.end));
    }

    public Range shift(long delta) {
        return new Range(Math.addExact(start, delta), Math.addExact(end, delta));
    }

    @Override
    public int compareTo(Range other) {
        int byStart = Long.compare(start, other.start);
        return byStart != 0 ? byStart : Long.compare(end, other.end);
    }

    @Override
    public String toString() {
        return "[" + start + "," + end + ")";
    }
}
