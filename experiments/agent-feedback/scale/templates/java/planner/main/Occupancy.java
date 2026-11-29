package kestrel.planner;

import java.util.List;
import kestrel.range.Range;

/** How a resource is taken within a window: the blocks of uninterrupted use, and the minutes they add up to. */
public record Occupancy(String resource, Range window, List<Range> blocks, long occupied) {

    public Occupancy {
        blocks = List.copyOf(blocks);
    }

    /** The share of the window that is taken, from 0 to 1. */
    public double utilisation() {
        return window.isEmpty() ? 0 : (double) occupied / window.length();
    }
}
