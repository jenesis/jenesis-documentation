package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.numeric.Rational;
import @@PKG@@.@@Q@@;
import @@PKG@@.@@Q@@Unit;
import @@PKG@@.@@Q@@s;
import org.junit.jupiter.api.Test;

class @@Q@@Test {

    /** Each row: from, to, and how many of the second unit one of the first is. */
    private static final String[][] FACTORS = {
@@FACTOR_ROWS@@
    };

    @Test
    void convertsBetweenEveryPairOfUnits() {
        assertEquals(@@Q@@Unit.values().length * @@Q@@Unit.values().length, FACTORS.length);
        for (String[] row : FACTORS) {
            @@Q@@Unit from = @@Q@@Unit.ofSymbol(row[0]);
            @@Q@@Unit to = @@Q@@Unit.ofSymbol(row[1]);
            assertEquals(Rational.parse(row[2]), @@Q@@.of(1, from).in(to), row[0] + " in " + row[1]);
            assertEquals(Rational.parse(row[2]), @@Q@@s.factor(from, to));
        }
    }

    @Test
    void parsesAnAmountWithItsUnit() {
        assertEquals(@@Q@@.of(Rational.parse("12.5"), @@Q@@Unit.@@FIRSTCONST@@), @@Q@@.parse("12.5 @@FIRSTSYMBOL@@"));
        assertEquals(@@Q@@.of(3, @@Q@@Unit.@@LASTCONST@@), @@Q@@.parse(" 3@@LASTSYMBOL@@ "));
        assertEquals(@@Q@@.of(7, @@Q@@Unit.base()), @@Q@@.parse("7"));
        assertThrows(IllegalArgumentException.class, () -> @@Q@@.parse("7 parsecs"));
        assertThrows(IllegalArgumentException.class, () -> @@Q@@.parse("@@FIRSTSYMBOL@@"));
    }

    @Test
    void formatsAndParsesBack() {
        for (@@Q@@Unit unit : @@Q@@Unit.values()) {
            for (long thousandths = 1; thousandths < 4000; thousandths += 13) {
                @@Q@@ value = @@Q@@.of(Rational.of(thousandths, 1000), unit);
                assertEquals(value, @@Q@@.parse(value.format(unit, 3)));
            }
        }
    }

    @Test
    void addsAndComparesAcrossUnits() {
        @@Q@@ small = @@Q@@.of(1, @@Q@@Unit.@@SMALLCONST@@);
        @@Q@@ large = @@Q@@.of(1, @@Q@@Unit.@@LARGECONST@@);
        assertTrue(small.compareTo(large) < 0);
        assertEquals(large, large.plus(small).minus(small));
        assertEquals(large.plus(large), large.times(Rational.of(2)));
        assertEquals(large.plus(small), @@Q@@s.sum(List.of(small, large)));
    }

    @Test
    void picksTheLargestUnitThatFits() {
        assertEquals(@@Q@@Unit.@@LARGECONST@@, @@Q@@.of(1, @@Q@@Unit.@@LARGECONST@@).bestUnit());
        assertEquals(@@Q@@Unit.@@LARGECONST@@, @@Q@@.of(5, @@Q@@Unit.@@LARGECONST@@).bestUnit());
        assertEquals(@@Q@@Unit.@@SMALLCONST@@, @@Q@@.of(Rational.of(1, 1000), @@Q@@Unit.@@SMALLCONST@@).bestUnit());
    }

    @Test
    void readsListsAndWritesLadders() {
        List<@@Q@@> values = @@Q@@s.parseAll("1 @@FIRSTSYMBOL@@, 2 @@LASTSYMBOL@@,, 3");
        assertEquals(3, values.size());
        assertEquals(@@Q@@.of(2, @@Q@@Unit.@@LASTCONST@@), values.get(1));
        List<String> ladder = @@Q@@s.ladder(@@Q@@.of(1, @@Q@@Unit.base()), 2);
        assertEquals(@@Q@@Unit.values().length, ladder.size());
        assertTrue(ladder.contains("1.00 @@BASESYMBOL@@"));
    }
}
