package @@PKG@@;

import kestrel.numeric.Rational;

/** An exact @@quantity@@, held in @@BASESYMBOL@@. */
public record @@Q@@(Rational amount) implements Comparable<@@Q@@> {

    public static final @@Q@@ ZERO = new @@Q@@(Rational.ZERO);

    public static @@Q@@ of(Rational amount, @@Q@@Unit unit) {
        return new @@Q@@(amount.times(unit.factor()));
    }

    public static @@Q@@ of(long amount, @@Q@@Unit unit) {
        return of(Rational.of(amount), unit);
    }

    /** Reads a number followed by a unit, as in {@code @@EXAMPLE@@}; a number alone is taken in @@BASESYMBOL@@. */
    public static @@Q@@ parse(String text) {
        String trimmed = text.trim();
        int split = 0;
        while (split < trimmed.length() && isNumeric(trimmed.charAt(split), split == 0)) {
            split++;
        }
        if (split == 0) {
            throw new IllegalArgumentException("No amount in: " + text);
        }
        Rational amount = Rational.parse(trimmed.substring(0, split));
        String symbol = trimmed.substring(split).trim();
        return of(amount, symbol.isEmpty() ? @@Q@@Unit.base() : @@Q@@Unit.ofSymbol(symbol));
    }

    private static boolean isNumeric(char character, boolean first) {
        return character >= '0' && character <= '9' || character == '.' || first && (character == '-' || character == '+');
    }

    /** The amount expressed in another unit. */
    public Rational in(@@Q@@Unit unit) {
        return amount.dividedBy(unit.factor());
    }

    public @@Q@@ plus(@@Q@@ other) {
        return new @@Q@@(amount.plus(other.amount));
    }

    public @@Q@@ minus(@@Q@@ other) {
        return new @@Q@@(amount.minus(other.amount));
    }

    public @@Q@@ times(Rational factor) {
        return new @@Q@@(amount.times(factor));
    }

    /** The largest unit in which the amount is at least one, or the smallest unit there is. */
    public @@Q@@Unit bestUnit() {
        @@Q@@Unit best = null;
        @@Q@@Unit smallest = @@Q@@Unit.base();
        Rational size = amount.abs();
        for (@@Q@@Unit unit : @@Q@@Unit.values()) {
            if (unit.factor().compareTo(smallest.factor()) < 0) {
                smallest = unit;
            }
            if (unit.factor().compareTo(size) <= 0 && (best == null || unit.factor().compareTo(best.factor()) > 0)) {
                best = unit;
            }
        }
        return best == null ? smallest : best;
    }

    public String format(@@Q@@Unit unit, int decimals) {
        return in(unit).toDecimal(decimals) + " " + unit.symbol();
    }

    @Override
    public int compareTo(@@Q@@ other) {
        return amount.compareTo(other.amount);
    }

    @Override
    public String toString() {
        return amount + " " + @@Q@@Unit.base().symbol();
    }
}
