package @@PKG@@;

import @@RANDOM_PKG@@.@@Name@@Random;

/** Picks an index with a probability proportional to its weight, drawn with a @@TITLE@@ generator. */
public final class @@Name@@WeightedChoice {

    private final double[] cumulative;

    public @@Name@@WeightedChoice(double... weights) {
        if (weights.length == 0) {
            throw new IllegalArgumentException("There is nothing to choose from");
        }
        cumulative = new double[weights.length];
        double total = 0;
        for (int i = 0; i < weights.length; i++) {
            if (!(weights[i] >= 0) || Double.isInfinite(weights[i])) {
                throw new IllegalArgumentException("A weight is a finite number that is not negative, not " + weights[i]);
            }
            total += weights[i];
            cumulative[i] = total;
        }
        if (total <= 0) {
            throw new IllegalArgumentException("The weights add up to nothing");
        }
    }

    public int size() {
        return cumulative.length;
    }

    public int next(@@Name@@Random random) {
        return indexOf(random.nextDouble() * cumulative[cumulative.length - 1]);
    }

    /** The index whose share of the total holds {@code point}: the first whose cumulative weight exceeds it. */
    int indexOf(double point) {
        int low = 0;
        int high = cumulative.length - 1;
        while (low < high) {
            int middle = (low + high) >>> 1;
            if (cumulative[middle] > point) {
                high = middle;
            } else {
                low = middle + 1;
            }
        }
        return low;
    }
}
