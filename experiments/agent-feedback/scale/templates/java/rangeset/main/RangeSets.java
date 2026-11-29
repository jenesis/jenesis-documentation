package kestrel.rangeset;

import java.util.Collection;
import java.util.Optional;
import kestrel.range.Range;

/** Operations over range sets. */
public final class RangeSets {

    private RangeSets() {
    }

    public static RangeSet unionAll(Collection<RangeSet> sets) {
        RangeSet result = RangeSet.empty();
        for (RangeSet set : sets) {
            result = result.union(set);
        }
        return result;
    }

    /** The values every one of the sets holds; the empty set where no set is given. */
    public static RangeSet intersectionAll(Collection<RangeSet> sets) {
        RangeSet result = null;
        for (RangeSet set : sets) {
            result = result == null ? set : result.intersection(set);
        }
        return result == null ? RangeSet.empty() : result;
    }

    /** The share of the window that the set covers, from 0 to 1. */
    public static double coverage(RangeSet set, Range window) {
        if (window.isEmpty()) {
            return 0;
        }
        long covered = window.length() - set.complement(window).totalLength();
        return (double) covered / window.length();
    }

    /** The first range of the set that holds at least {@code length} values, cut to that length. */
    public static Optional<Range> firstFit(RangeSet set, long length) {
        if (length <= 0) {
            throw new IllegalArgumentException("The length must be positive, not " + length);
        }
        for (Range range : set) {
            if (range.length() >= length) {
                return Optional.of(Range.ofLength(range.start(), length));
            }
        }
        return Optional.empty();
    }

    /** The longest range of the set; the earliest of several that are equally long. */
    public static Optional<Range> longest(RangeSet set) {
        Range longest = null;
        for (Range range : set) {
            if (longest == null || range.length() > longest.length()) {
                longest = range;
            }
        }
        return Optional.ofNullable(longest);
    }
}
