package @@PKG@@;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import kestrel.numeric.Rational;

/** Operations over several values of @@quantity@@. */
public final class @@Q@@s {

    private @@Q@@s() {
    }

    public static @@Q@@ sum(Collection<@@Q@@> values) {
        @@Q@@ total = @@Q@@.ZERO;
        for (@@Q@@ value : values) {
            total = total.plus(value);
        }
        return total;
    }

    /** Reads a list such as {@code @@EXAMPLE@@, @@EXAMPLE@@}; empty entries are skipped. */
    public static List<@@Q@@> parseAll(String text) {
        List<@@Q@@> values = new ArrayList<>();
        for (String part : text.split(",")) {
            if (!part.isBlank()) {
                values.add(@@Q@@.parse(part));
            }
        }
        return values;
    }

    /** The conversion factor from one unit to another: how many {@code to} one {@code from} is. */
    public static Rational factor(@@Q@@Unit from, @@Q@@Unit to) {
        return from.factor().dividedBy(to.factor());
    }

    /** The value in every unit, one line per unit, with the given number of decimals. */
    public static List<String> ladder(@@Q@@ value, int decimals) {
        List<String> lines = new ArrayList<>();
        for (@@Q@@Unit unit : @@Q@@Unit.values()) {
            lines.add(value.format(unit, decimals));
        }
        return lines;
    }
}
