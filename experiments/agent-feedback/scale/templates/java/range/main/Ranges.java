package kestrel.range;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

/** Operations over several ranges. */
public final class Ranges {

    private Ranges() {
    }

    /** The smallest range that encloses every non-empty range given, if there is one. */
    public static Optional<Range> span(Collection<Range> ranges) {
        Range span = null;
        for (Range range : ranges) {
            if (!range.isEmpty()) {
                span = span == null ? range : span.span(range);
            }
        }
        return Optional.ofNullable(span);
    }

    public static List<Range> sorted(Collection<Range> ranges) {
        List<Range> sorted = new ArrayList<>(ranges);
        sorted.sort(null);
        return sorted;
    }

    /** Cuts a range into consecutive pieces of {@code step} values; the last piece holds what is left. */
    public static List<Range> split(Range range, long step) {
        if (step <= 0) {
            throw new IllegalArgumentException("The step must be positive, not " + step);
        }
        List<Range> pieces = new ArrayList<>();
        for (long from = range.start(); from < range.end(); from += step) {
            pieces.add(new Range(from, Math.min(from + step, range.end())));
        }
        return pieces;
    }

    /** The values between two ranges that neither holds; empty where they touch or overlap. */
    public static Range gap(Range first, Range second) {
        Range lower = first.compareTo(second) <= 0 ? first : second;
        Range upper = lower == first ? second : first;
        return upper.start() <= lower.end() ? new Range(lower.end(), lower.end()) : new Range(lower.end(), upper.start());
    }

    /** Whether any two of the ranges share a value. */
    public static boolean anyOverlap(Collection<Range> ranges) {
        List<Range> sorted = sorted(ranges);
        long reached = Long.MIN_VALUE;
        for (Range range : sorted) {
            if (range.isEmpty()) {
                continue;
            }
            if (range.start() < reached) {
                return true;
            }
            reached = Math.max(reached, range.end());
        }
        return false;
    }
}
