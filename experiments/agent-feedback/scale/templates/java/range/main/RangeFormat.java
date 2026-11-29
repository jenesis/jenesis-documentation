package kestrel.range;

import java.util.ArrayList;
import java.util.List;
import kestrel.convert.ConverterRegistry;
import kestrel.convert.Converters;

/** Reads and writes ranges as text: {@code [3,9)} or {@code 3..9}, both without the end. */
public final class RangeFormat {

    private static final ConverterRegistry CONVERTERS = Converters.standard();

    private RangeFormat() {
    }

    public static Range parse(String text) {
        String trimmed = text.trim();
        String first;
        String second;
        if (trimmed.startsWith("[") && trimmed.endsWith(")")) {
            int comma = trimmed.indexOf(',');
            if (comma < 0) {
                throw new IllegalArgumentException("No comma in the range " + text);
            }
            first = trimmed.substring(1, comma);
            second = trimmed.substring(comma + 1, trimmed.length() - 1);
        } else {
            int dots = trimmed.indexOf("..");
            if (dots < 0) {
                throw new IllegalArgumentException("Neither [a,b) nor a..b: " + text);
            }
            first = trimmed.substring(0, dots);
            second = trimmed.substring(dots + 2);
        }
        return new Range(CONVERTERS.convert("long", first, Long.class), CONVERTERS.convert("long", second, Long.class));
    }

    /** Reads ranges separated by semicolons; empty entries are skipped. */
    public static List<Range> parseAll(String text) {
        List<Range> ranges = new ArrayList<>();
        for (String part : text.split(";")) {
            if (!part.isBlank()) {
                ranges.add(parse(part));
            }
        }
        return ranges;
    }

    public static String format(Range range) {
        return range.start() + ".." + range.end();
    }

    public static String formatAll(List<Range> ranges) {
        StringBuilder text = new StringBuilder();
        for (Range range : ranges) {
            if (!text.isEmpty()) {
                text.append(';');
            }
            text.append(format(range));
        }
        return text.toString();
    }
}
