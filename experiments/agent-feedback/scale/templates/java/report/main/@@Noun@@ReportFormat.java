package @@PKG@@;

import kestrel.units.duration.DurationUnit;

/** How the lines of a report are written. */
public record @@Noun@@ReportFormat(DurationUnit unit, int decimals, int nameWidth) {

    public static final @@Noun@@ReportFormat DEFAULT = new @@Noun@@ReportFormat(DurationUnit.@@REPORT_UNIT@@, @@REPORT_DECIMALS@@, 12);

    public @@Noun@@ReportFormat {
        if (nameWidth < 1) {
            throw new IllegalArgumentException("The names need a column of at least one character");
        }
    }

    public String line(@@Noun@@ReportRow row) {
        return pad(row.name(), nameWidth) + " " + padLeft(row.reserved().format(unit, decimals), 10)
                + " " + padLeft(Integer.toString(row.reservations()), 3) + " " + padLeft(percent(row.utilisation()), 6);
    }

    /** A share from 0 to 1 as a percentage with one decimal, as in {@code 12.5%}. */
    public static String percent(double share) {
        long tenths = Math.round(share * 1000);
        return tenths / 10 + "." + tenths % 10 + "%";
    }

    private static String pad(String text, int width) {
        return text.length() >= width ? text.substring(0, width) : text + " ".repeat(width - text.length());
    }

    private static String padLeft(String text, int width) {
        return text.length() >= width ? text : " ".repeat(width - text.length()) + text;
    }
}
