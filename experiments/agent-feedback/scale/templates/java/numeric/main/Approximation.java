package kestrel.numeric;

/** Finds the fraction with a bounded denominator that lies closest to a floating point number. */
public final class Approximation {

    private Approximation() {
    }

    /**
     * Walks the continued fraction of {@code value} and returns its last convergent whose denominator does not
     * exceed {@code maxDenominator}.
     */
    public static Rational of(double value, long maxDenominator) {
        if (Double.isNaN(value) || Double.isInfinite(value)) {
            throw new ArithmeticException("Not a finite number: " + value);
        }
        if (maxDenominator < 1) {
            throw new IllegalArgumentException("The largest denominator must be positive, not " + maxDenominator);
        }
        boolean negative = value < 0;
        double rest = Math.abs(value);
        if (rest > Long.MAX_VALUE / 2) {
            throw new ArithmeticException("Too large to approximate: " + value);
        }
        long previousNumerator = 1, previousDenominator = 0;
        long whole = (long) Math.floor(rest);
        long numerator = whole, denominator = 1;
        rest -= whole;
        for (int step = 0; step < 64 && rest > 1e-12; step++) {
            double inverse = 1.0 / rest;
            long term = (long) Math.floor(inverse);
            long nextDenominator = term * denominator + previousDenominator;
            if (nextDenominator > maxDenominator || nextDenominator < 0) {
                break;
            }
            long nextNumerator = term * numerator + previousNumerator;
            previousNumerator = numerator;
            previousDenominator = denominator;
            numerator = nextNumerator;
            denominator = nextDenominator;
            rest = inverse - term;
        }
        return new Rational(negative ? -numerator : numerator, denominator);
    }

    /** The distance between a fraction and the number it stands for. */
    public static double error(Rational fraction, double value) {
        return Math.abs(fraction.toDouble() - value);
    }
}
