package kestrel.convert;

import java.util.Locale;
import kestrel.numeric.Rational;

/** The converters every registry starts with, and the registry of all converters this library ships. */
public final class Converters {

    private static final ConverterRegistry STANDARD = build();

    private Converters() {
    }

    /** The registry of the built-in converters and of those the other modules contribute. */
    public static ConverterRegistry standard() {
        return STANDARD;
    }

    /** Reads a whole number; digits may be grouped with underscores, as in {@code 1_000_000}. */
    public static long toLong(String text) {
        String trimmed = text.trim();
        if (trimmed.startsWith("_") || trimmed.endsWith("_") || trimmed.contains("__")) {
            throw new NumberFormatException("Misplaced underscore in: " + text);
        }
        return Long.parseLong(trimmed.replace("_", ""));
    }

    public static int toInt(String text) {
        return Math.toIntExact(toLong(text));
    }

    public static boolean toBoolean(String text) {
        return switch (text.trim().toLowerCase(Locale.ROOT)) {
            case "true", "yes", "on", "1" -> true;
            case "false", "no", "off", "0" -> false;
            default -> throw new IllegalArgumentException("Neither true nor false: " + text);
        };
    }

    private static ConverterRegistry build() {
        ConverterRegistry registry = new ConverterRegistry();
        registry.register("long", Converters::toLong);
        registry.register("int", Converters::toInt);
        registry.register("boolean", Converters::toBoolean);
        registry.register("rational", Rational::parse);
        StandardConverters.registerAll(registry);
        return registry;
    }
}
