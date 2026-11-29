package @@PKG@@;

/** A summary of an allocator: the @@things@@ in use, those that are free, and the runs the free ones form. */
public record @@Kind@@Usage(long used, long available, int freeRuns, long largestFreeRun) {

    /** How scattered the free @@things@@ are, from 0, all in one run, towards 1. */
    public double fragmentation() {
        return available == 0 ? 0 : 1.0 - (double) largestFreeRun / available;
    }
}
