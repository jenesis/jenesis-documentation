package @@PKG@@;

import kestrel.numeric.Rational;

/** The units a @@quantity@@ is written in, each with its size in @@BASESYMBOL@@. */
public enum @@Q@@Unit {
@@UNIT_CONSTANTS@@

    private final String symbol;
    private final Rational factor;

    @@Q@@Unit(String symbol, String factor) {
        this.symbol = symbol;
        this.factor = Rational.parse(factor);
    }

    public String symbol() {
        return symbol;
    }

    /** How many @@BASESYMBOL@@ one of this unit is. */
    public Rational factor() {
        return factor;
    }

    public static @@Q@@Unit base() {
        return @@BASECONST@@;
    }

    public static @@Q@@Unit ofSymbol(String symbol) {
        for (@@Q@@Unit unit : values()) {
            if (unit.symbol.equals(symbol)) {
                return unit;
            }
        }
        throw new IllegalArgumentException("No unit of @@quantity@@ is written " + symbol);
    }
}
