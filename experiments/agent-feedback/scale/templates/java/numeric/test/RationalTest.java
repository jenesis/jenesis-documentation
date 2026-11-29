package kestrel.numeric.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import kestrel.numeric.Approximation;
import kestrel.numeric.Rational;
import kestrel.numeric.Rationals;
import org.junit.jupiter.api.Test;

class RationalTest {

    @Test
    void keepsLowestTermsAndAPositiveDenominator() {
        assertEquals(new Rational(1, 2), new Rational(2, 4));
        assertEquals(new Rational(-1, 2), new Rational(3, -6));
        assertEquals(1, new Rational(0, -5).denominator());
        assertThrows(ArithmeticException.class, () -> new Rational(1, 0));
    }

    @Test
    void parsesFractionsWholeNumbersAndDecimals() {
        assertEquals(Rational.of(3, 4), Rational.parse("3/4"));
        assertEquals(Rational.of(3, 4), Rational.parse(" 0.75 "));
        assertEquals(Rational.of(-11, 4), Rational.parse("-2.75"));
        assertEquals(Rational.of(-1, 2), Rational.parse("-.5"));
        assertEquals(Rational.of(42), Rational.parse("42"));
        assertThrows(NumberFormatException.class, () -> Rational.parse("1.2.3"));
        assertThrows(NumberFormatException.class, () -> Rational.parse(""));
    }

    @Test
    void arithmeticAgreesWithItsInverse() {
        for (long a = -40; a <= 40; a++) {
            for (long b = 1; b <= 25; b++) {
                Rational left = Rational.of(a, b);
                for (long c = 1; c <= 12; c++) {
                    Rational right = Rational.of(c * 7 - 40, c);
                    assertEquals(left, left.plus(right).minus(right));
                    if (right.signum() != 0) {
                        assertEquals(left, left.times(right).dividedBy(right));
                    }
                    assertEquals(left.plus(right), right.plus(left));
                    assertEquals(Long.signum(a * c - (c * 7 - 40) * b), left.compareTo(right));
                }
            }
        }
    }

    @Test
    void writesDecimalsRoundingHalfAwayFromZero() {
        assertEquals("0.33", Rational.of(1, 3).toDecimal(2));
        assertEquals("0.67", Rational.of(2, 3).toDecimal(2));
        assertEquals("-0.125", Rational.of(-1, 8).toDecimal(3));
        assertEquals("-0.13", Rational.of(-1, 8).toDecimal(2));
        assertEquals("3", Rational.of(5, 2).toDecimal(0));
        assertEquals("0.00", Rational.of(1, 1000).toDecimal(2));
        assertEquals("0.00", Rational.of(-1, 1000).toDecimal(2));
        assertEquals("12.500", Rational.of(25, 2).toDecimal(3));
    }

    @Test
    void decimalsParseBackToTheSameValue() {
        for (long n = -5000; n <= 5000; n += 7) {
            Rational value = Rational.of(n, 1000);
            assertEquals(value, Rational.parse(value.toDecimal(3)));
        }
    }

    @Test
    void floorsTowardsNegativeInfinity() {
        assertEquals(2, Rational.of(5, 2).floor());
        assertEquals(-3, Rational.of(-5, 2).floor());
        assertEquals(-2, Rational.of(-4, 2).floor());
    }

    @Test
    void approximatesWithinTheDenominatorBound() {
        assertEquals(Rational.of(22, 7), Approximation.of(Math.PI, 10));
        assertEquals(Rational.of(355, 113), Approximation.of(Math.PI, 1000));
        assertEquals(Rational.of(-1, 3), Approximation.of(-1.0 / 3.0, 100));
        for (int i = 1; i < 3000; i++) {
            double value = Math.sqrt(i) / 3.0;
            Rational fraction = Approximation.of(value, 10_000);
            assertTrue(fraction.denominator() <= 10_000);
            assertTrue(Approximation.error(fraction, value) < 1e-4, () -> "Too far from " + value + ": " + fraction);
        }
    }

    @Test
    void sharesATotalExactly() {
        List<Rational> weights = new ArrayList<>();
        for (int i = 1; i <= 30; i++) {
            weights.add(Rational.of(i, 7));
        }
        List<Rational> parts = Rationals.share(Rational.of(1000), weights);
        assertEquals(Rational.of(1000), Rationals.sum(parts));
        assertEquals(Rationals.max(parts), parts.get(29));
        assertEquals(Rationals.min(parts), parts.get(0));
        assertEquals(Rational.of(100, 3), Rationals.mean(parts));
    }
}
