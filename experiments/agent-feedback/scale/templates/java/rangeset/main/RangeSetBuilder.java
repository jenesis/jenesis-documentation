package kestrel.rangeset;

import java.util.Collection;
import kestrel.range.Range;

/** Collects additions and removals and builds the set they leave. */
public final class RangeSetBuilder {

    private RangeSet set;

    public RangeSetBuilder() {
        this(RangeSet.empty());
    }

    public RangeSetBuilder(RangeSet initial) {
        this.set = initial;
    }

    public RangeSetBuilder add(Range range) {
        set = set.add(range);
        return this;
    }

    public RangeSetBuilder add(long start, long end) {
        return add(new Range(start, end));
    }

    public RangeSetBuilder addAll(Collection<Range> ranges) {
        for (Range range : ranges) {
            set = set.add(range);
        }
        return this;
    }

    public RangeSetBuilder remove(Range range) {
        set = set.remove(range);
        return this;
    }

    public RangeSetBuilder remove(long start, long end) {
        return remove(new Range(start, end));
    }

    public RangeSet build() {
        return set;
    }
}
