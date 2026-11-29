package @@PKG@@;

/** Counts how often each of a number of outcomes was drawn, and measures how far the counts are from expected ones. */
public final class @@Name@@Histogram {

    private final long[] counts;
    private long total;

    public @@Name@@Histogram(int outcomes) {
        if (outcomes < 1) {
            throw new IllegalArgumentException("There is at least one outcome, not " + outcomes);
        }
        counts = new long[outcomes];
    }

    public void record(int outcome) {
        counts[outcome]++;
        total++;
    }

    public long count(int outcome) {
        return counts[outcome];
    }

    public long total() {
        return total;
    }

    /** The share of the draws that gave the outcome, from 0 to 1. */
    public double share(int outcome) {
        return total == 0 ? 0 : (double) counts[outcome] / total;
    }

    /**
     * Pearson's chi-squared statistic of the counts against the shares expected of them, which are scaled to add up
     * to one. An outcome that is expected never and was drawn makes the statistic infinite.
     */
    public double chiSquared(double... expected) {
        if (expected.length != counts.length) {
            throw new IllegalArgumentException("A share is expected of each of the " + counts.length + " outcomes");
        }
        double sum = 0;
        for (double share : expected) {
            sum += share;
        }
        double statistic = 0;
        for (int i = 0; i < counts.length; i++) {
            double wanted = expected[i] / sum * total;
            double off = counts[i] - wanted;
            if (wanted > 0) {
                statistic += off * off / wanted;
            } else if (counts[i] > 0) {
                return Double.POSITIVE_INFINITY;
            }
        }
        return statistic;
    }
}
