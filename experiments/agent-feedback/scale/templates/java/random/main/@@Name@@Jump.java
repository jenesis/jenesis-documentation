package @@PKG@@;

/** Moves a @@TITLE@@ generator many steps ahead without computing the numbers in between. */
public final class @@Name@@Jump {

    private @@Name@@Jump() {
    }

    /**
     * Advances the generator by {@code steps} steps. A step maps the state x to a*x + c; applying that map twice is
     * again such a map, so the map of many steps is found by repeated squaring.
     */
    public static void skip(@@Name@@Random random, long steps) {
        if (steps < 0) {
            throw new IllegalArgumentException("A generator cannot step back: " + steps);
        }
        long multiplier = 1;
        long increment = 0;
        long stepMultiplier = @@Name@@Random.MULTIPLIER;
        long stepIncrement = @@Name@@Random.INCREMENT;
        for (long left = steps; left != 0; left >>>= 1) {
            if ((left & 1) != 0) {
                multiplier = multiplier * stepMultiplier;
                increment = increment * stepMultiplier + stepIncrement;
            }
            stepIncrement = (stepMultiplier + 1) * stepIncrement;
            stepMultiplier = stepMultiplier * stepMultiplier;
        }
        random.state(random.state() * multiplier + increment);
    }

    /** A generator that starts where {@code random} will be after {@code steps} steps; the original is not moved. */
    public static @@Name@@Random fork(@@Name@@Random random, long steps) {
        @@Name@@Random fork = new @@Name@@Random(random.state());
        skip(fork, steps);
        return fork;
    }
}
