package kestrel.convert.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import kestrel.convert.ConversionException;
import kestrel.convert.ConverterRegistry;
import kestrel.convert.Converters;
import kestrel.numeric.Rational;
import org.junit.jupiter.api.Test;

class ConvertersTest {

    @Test
    void readsWholeNumbers() {
        assertEquals(1_000_000L, Converters.toLong(" 1_000_000 "));
        assertEquals(-42L, Converters.toLong("-42"));
        assertEquals(7, Converters.toInt("7"));
        assertThrows(NumberFormatException.class, () -> Converters.toLong("_1"));
        assertThrows(NumberFormatException.class, () -> Converters.toLong("1__0"));
        assertThrows(ArithmeticException.class, () -> Converters.toInt("3000000000"));
        for (long value = -20_000; value < 20_000; value += 3) {
            assertEquals(value, Converters.toLong(Long.toString(value)));
        }
    }

    @Test
    void readsBooleans() {
        assertTrue(Converters.toBoolean("Yes"));
        assertFalse(Converters.toBoolean(" off "));
        assertThrows(IllegalArgumentException.class, () -> Converters.toBoolean("maybe"));
    }

    @Test
    void theStandardRegistryHoldsTheBuiltIns() {
        ConverterRegistry registry = Converters.standard();
        assertSame(registry, Converters.standard());
        assertEquals(12L, registry.convert("long", "12"));
        assertEquals(Rational.of(1, 4), registry.convert("rational", "0.25", Rational.class));
        assertEquals(Boolean.TRUE, registry.convert("boolean", "on"));
        assertTrue(registry.names().contains("int"));
    }

    @Test
    void namesTheConverterThatFailed() {
        ConverterRegistry registry = Converters.standard();
        ConversionException unreadable = assertThrows(ConversionException.class, () -> registry.convert("long", "x"));
        assertEquals("long", unreadable.converter());
        assertThrows(ConversionException.class, () -> registry.convert("no-such-thing", "1"));
        assertThrows(ConversionException.class, () -> registry.convert("long", "1", String.class));
    }

    @Test
    void refusesASecondConverterOfAName() {
        ConverterRegistry registry = new ConverterRegistry().register("upper", String::toUpperCase);
        assertEquals("ABC", registry.convert("upper", "abc"));
        assertTrue(registry.supports("upper"));
        assertThrows(IllegalArgumentException.class, () -> registry.register("upper", String::trim));
        assertThrows(IllegalArgumentException.class, () -> registry.register(" ", String::trim));
    }
}
