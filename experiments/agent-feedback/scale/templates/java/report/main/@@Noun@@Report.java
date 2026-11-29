package @@PKG@@;

import java.util.ArrayList;
import java.util.List;
import @@BOOKING_PKG@@.@@Noun@@;
import @@BOOKING_PKG@@.@@Noun@@Booking;
import kestrel.planner.Occupancy;
import kestrel.range.Range;
import kestrel.units.duration.Duration;
import kestrel.units.duration.DurationUnit;

/** Reports how the @@nouns@@ of a booking are used within a window. */
public final class @@Noun@@Report {

    private final @@Noun@@Booking booking;

    public @@Noun@@Report(@@Noun@@Booking booking) {
        this.booking = booking;
    }

    /** One row per @@noun@@, in the order of the names. */
    public List<@@Noun@@ReportRow> rows(Range window) {
        List<@@Noun@@ReportRow> rows = new ArrayList<>();
        for (@@Noun@@ @@noun@@ : booking.@@nouns@@()) {
            Occupancy occupancy = booking.planner().occupancy(@@noun@@.name(), window);
            rows.add(new @@Noun@@ReportRow(
                    @@noun@@.name(),
                    Duration.of(occupancy.occupied(), DurationUnit.MIN),
                    booking.calendar().bookings(@@noun@@.name()).stream()
                            .filter(held -> held.interval().overlaps(window))
                            .mapToInt(held -> 1).sum(),
                    occupancy.utilisation()));
        }
        return rows;
    }

    /** The time all @@nouns@@ together are reserved within the window. */
    public Duration total(Range window) {
        Duration total = Duration.ZERO;
        for (@@Noun@@ReportRow row : rows(window)) {
            total = total.plus(row.reserved());
        }
        return total;
    }

    /** The report as text: a line per @@noun@@ and a last line with the total. */
    public String render(Range window, @@Noun@@ReportFormat format) {
        StringBuilder text = new StringBuilder();
        for (@@Noun@@ReportRow row : rows(window)) {
            text.append(format.line(row)).append('\n');
        }
        return text.append("total ").append(total(window).format(format.unit(), format.decimals())).append('\n').toString();
    }
}
