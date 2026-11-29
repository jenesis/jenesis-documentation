package kestrel.numeric;

import java.math.BigInteger;

/**
 * An exact fraction of two longs, always kept in lowest terms with a positive denominator. Arithmetic that leaves
 * the range of a long throws an {@link ArithmeticException} rather than wrapping around.
 */
public record Rational(long numerator, long denominator) implements Comparable<Rational> {

    public static final Rational ZERO = new Rational(0, 1);
    public static final Rational ONE = new Rational(1, 1);

    public Rational {
        if (denominator == 0) {
            throw new ArithmeticException("A fraction cannot have the denominator zero");
        }
        if (denominator < 0) {
            numerator = Math.negateExact(numerator);
            denominator = Math.negateExact(denominator);
        }
        long divisor = gcd(Math.abs(numerator), denominator);
        if (divisor > 1) {
            numerator /= divisor;
            denominator /= divisor;
        }
    }

    public static Rational of(long value) {
        return new Rational(value, 1);
    }

    public static Rational of(long numerator, long denominator) {
        return new Rational(numerator, denominator);
    }

    /** Reads a fraction written as {@code 3/4}, a whole number, or a decimal such as {@code -2.75}. */
    public static Rational parse(String text) {
        String trimmed = text.trim();
        if (trimmed.isEmpty()) {
            throw new NumberFormatException("An empty text is no number");
        }
        int slash = trimmed.indexOf('/');
        if (slash >= 0) {
            return new Rational(
                    Long.parseLong(trimmed.substring(0, slash).trim()),
                    Long.parseLong(trimmed.substring(slash + 1).trim()));
        }
        int point = trimmed.indexOf('.');
        if (point < 0) {
            return of(Long.parseLong(trimmed));
        }
        String digits = trimmed.substring(point + 1);
        if (digits.isEmpty() || digits.length() > 18 || !digits.chars().allMatch(Character::isDigit)) {
            throw new NumberFormatException("Not a decimal number: " + text);
        }
        String whole = trimmed.substring(0, point);
        boolean negative = whole.startsWith("-");
        long scale = 1;
        for (int i = 0; i < digits.length(); i++) {
            scale *= 10;
        }
        long integral = whole.isEmpty() || whole.equals("-") || whole.equals("+") ? 0 : Math.abs(Long.parseLong(whole));
        long numerator = Math.addExact(Math.multiplyExact(integral, scale), Long.parseLong(digits));
        return new Rational(negative ? -numerator : numerator, scale);
    }

    public Rational plus(Rational other) {
        long divisor = gcd(denominator, other.denominator);
        long left = Math.multiplyExact(numerator, other.denominator / divisor);
        long right = Math.multiplyExact(other.numerator, denominator / divisor);
        return new Rational(Math.addExact(left, right), Math.multiplyExact(denominator, other.denominator / divisor));
    }

    public Rational minus(Rational other) {
        return plus(other.negate());
    }

    public Rational times(Rational other) {
        // Cancelling across the two fractions first keeps the products small.
        long first = gcd(Math.abs(numerator), other.denominator);
        long second = gcd(Math.abs(other.numerator), denominator);
        return new Rational(
                Math.multiplyExact(numerator / first, other.numerator / second),
                Math.multiplyExact(denominator / second, other.denominator / first));
    }

    public Rational dividedBy(Rational other) {
        return times(other.reciprocal());
    }

    public Rational negate() {
        return new Rational(Math.negateExact(numerator), denominator);
    }

    public Rational reciprocal() {
        if (numerator == 0) {
            throw new ArithmeticException("Zero has no reciprocal");
        }
        return new Rational(denominator, numerator);
    }

    public Rational abs() {
        return numerator < 0 ? negate() : this;
    }

    public int signum() {
        return Long.signum(numerator);
    }

    public boolean isWhole() {
        return denominator == 1;
    }

    /** The largest whole number that is not greater than this fraction. */
    public long floor() {
        return Math.floorDiv(numerator, denominator);
    }

    public double toDouble() {
        return (double) numerator / (double) denominator;
    }

    /** Writes the fraction with exactly {@code decimals} digits after the point, a half rounded away from zero. */
    public String toDecimal(int decimals) {
        if (decimals < 0 || decimals > 18) {
            throw new IllegalArgumentException("Between 0 and 18 decimals can be written, not " + decimals);
        }
        BigInteger scale = BigInteger.TEN.pow(decimals);
        BigInteger scaled = BigInteger.valueOf(Math.abs(numerator)).multiply(scale);
        BigInteger divisor = BigInteger.valueOf(denominator);
        BigInteger[] parts = scaled.divideAndRemainder(divisor);
        BigInteger rounded = parts[1].shiftLeft(1).compareTo(divisor) >= 0 ? parts[0].add(BigInteger.ONE) : parts[0];
        String digits = rounded.toString();
        boolean negative = numerator < 0 && rounded.signum() != 0;
        if (decimals == 0) {
            return (negative ? "-" : "") + digits;
        }
        if (digits.length() <= decimals) {
            digits = "0".repeat(decimals - digits.length() + 1) + digits;
        }
        int point = digits.length() - decimals;
        return (negative ? "-" : "") + digits.substring(0, point) + "." + digits.substring(point);
    }

    @Override
    public int compareTo(Rational other) {
        BigInteger left = BigInteger.valueOf(numerator).multiply(BigInteger.valueOf(other.denominator));
        BigInteger right = BigInteger.valueOf(other.numerator).multiply(BigInteger.valueOf(denominator));
        return left.compareTo(right);
    }

    @Override
    public String toString() {
        return denominator == 1 ? Long.toString(numerator) : numerator + "/" + denominator;
    }

    static long gcd(long a, long b) {
        while (b != 0) {
            long remainder = a % b;
            a = b;
            b = remainder;
        }
        return a == 0 ? 1 : a;
    }
}
