package ledger.ingest;

import java.util.ArrayList;
import java.util.List;

/**
 * Splits a line of an export into its fields. The exports come from three shop systems, one of which pads its
 * fields with runs of blanks and tabs, so every field is cleaned before it is read.
 */
final class Fields {

    private Fields() {
    }

    static List<String> split(String line, char separator) {
        List<String> fields = new ArrayList<>(8);
        int start = 0;
        for (int index = 0; index < line.length(); index++) {
            if (line.charAt(index) == separator) {
                fields.add(clean(line.substring(start, index)));
                start = index + 1;
            }
        }
        fields.add(clean(line.substring(start)));
        return fields;
    }

    static String clean(String field) {
        return field.replaceAll("[\\s\\u00A0]+", " ").strip();
    }
}
