package @@PKG@@;

import kestrel.range.Range;
import kestrel.rangeset.RangeSet;
import kestrel.rangeset.RangeSets;

/** Hands out runs of consecutive @@things@@ between {@value #FIRST} and {@value #LIMIT}, the lowest free run first. */
public final class @@Kind@@Allocator {

    /** The first of the @@things@@ that can be handed out. */
    public static final long FIRST = @@FIRST@@L;
    /** The end of the @@things@@: the first that cannot be handed out. */
    public static final long LIMIT = @@LIMIT@@L;
    /** Every run starts on a multiple of this. */
    public static final long ALIGNMENT = @@ALIGNMENT@@L;

    private static final Range ALL = Range.of(FIRST, LIMIT);

    private RangeSet used = RangeSet.empty();

    /** Hands out the lowest run of {@code count} free @@things@@. */
    public Range allocate(long count) {
        if (count < 1) {
            throw new IllegalArgumentException("At least one of the @@things@@ is asked for, not " + count);
        }
        for (Range free : used.complement(ALL)) {
            long start = Math.ceilDiv(free.start(), ALIGNMENT) * ALIGNMENT;
            if (start + count <= free.end()) {
                Range run = Range.ofLength(start, count);
                used = used.add(run);
                return run;
            }
        }
        throw new @@Kind@@ExhaustedException(count, available());
    }

    /** Takes the run named, and answers whether all of it was free. */
    public boolean reserve(Range run) {
        if (!ALL.encloses(run) || used.intersects(run)) {
            return false;
        }
        used = used.add(run);
        return true;
    }

    /** Gives a run back, wholly or in part; what was not handed out stays as it is. */
    public void release(Range run) {
        used = used.remove(run);
    }

    public boolean isAllocated(long value) {
        return used.contains(value);
    }

    public long used() {
        return used.totalLength();
    }

    public long available() {
        return ALL.length() - used.totalLength();
    }

    public @@Kind@@Usage usage() {
        RangeSet free = used.complement(ALL);
        return new @@Kind@@Usage(used(), available(), free.size(),
                RangeSets.longest(free).map(Range::length).orElse(0L));
    }
}
