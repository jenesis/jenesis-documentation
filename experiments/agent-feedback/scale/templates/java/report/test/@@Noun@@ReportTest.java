package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import @@BOOKING_PKG@@.@@Noun@@Booking;
import kestrel.range.Range;
import @@PKG@@.@@Noun@@Report;
import @@PKG@@.@@Noun@@ReportFormat;
import @@PKG@@.@@Noun@@ReportRow;
import kestrel.units.duration.Duration;
import kestrel.units.duration.DurationUnit;
import org.junit.jupiter.api.Test;

class @@Noun@@ReportTest {

    private static final long SLOT = @@Noun@@Booking.SLOT;
    private static final Range DAY = Range.of(0, 48 * SLOT);

    @Test
    void countsReservedTimePer@@Noun@@() {
        @@Noun@@Booking booking = new @@Noun@@Booking();
        booking.add("@@A@@", 2);
        booking.add("@@B@@", 6);
        booking.reserve("@@A@@", 0, 6);
        booking.reserve("@@A@@", 12 * SLOT, 6);
        booking.reserve("@@B@@", 46 * SLOT, 4);
        List<@@Noun@@ReportRow> rows = new @@Noun@@Report(booking).rows(DAY);
        assertEquals(2, rows.size());
        assertEquals(new @@Noun@@ReportRow("@@A@@", Duration.of(12 * SLOT, DurationUnit.MIN), 2, 0.25), rows.get(0));
        assertEquals(Duration.of(2 * SLOT, DurationUnit.MIN), rows.get(1).reserved());
        assertEquals(1, rows.get(1).reservations());
        assertEquals(Duration.of(14 * SLOT, DurationUnit.MIN), new @@Noun@@Report(booking).total(DAY));
    }

    @Test
    void writesALinePer@@Noun@@AndATotal() {
        @@Noun@@Booking booking = new @@Noun@@Booking();
        booking.add("@@A@@", 2);
        booking.reserve("@@A@@", 0, 12);
        String text = new @@Noun@@Report(booking).render(DAY, new @@Noun@@ReportFormat(DurationUnit.MIN, 0, 8));
        String name = "@@A@@".length() >= 8 ? "@@A@@".substring(0, 8) : "@@A@@" + " ".repeat(8 - "@@A@@".length());
        String minutes = 12 * SLOT + " min";
        assertEquals(name + " " + " ".repeat(10 - minutes.length()) + minutes + "   1  25.0%\ntotal " + minutes + "\n", text);
        assertTrue(new @@Noun@@Report(booking).render(DAY, @@Noun@@ReportFormat.DEFAULT).contains(" @@REPORT_SYMBOL@@\n"));
    }

    @Test
    void writesPercentages() {
        assertEquals("0.0%", @@Noun@@ReportFormat.percent(0));
        assertEquals("12.5%", @@Noun@@ReportFormat.percent(0.125));
        assertEquals("100.0%", @@Noun@@ReportFormat.percent(1));
        assertEquals("33.3%", @@Noun@@ReportFormat.percent(1.0 / 3));
        assertThrows(IllegalArgumentException.class, () -> new @@Noun@@ReportFormat(DurationUnit.MIN, 0, 0));
    }

    @Test
    void reportsABusyWeek() {
        @@Noun@@Booking booking = new @@Noun@@Booking();
        for (int index = 0; index < 12; index++) {
            booking.add("@@A@@-" + (char) ('a' + index), 1 + index);
        }
        Range week = Range.of(0, 7 * 48 * SLOT);
        int reserved = 0;
        long slots = 0;
        for (int request = 0; request < 900; request++) {
            int length = 1 + request % 4;
            if (booking.reserveFirstAvailable(length, week, 1 + request % 12).isPresent()) {
                reserved++;
                slots += length;
            }
        }
        @@Noun@@Report report = new @@Noun@@Report(booking);
        assertEquals(Duration.of(slots * SLOT, DurationUnit.MIN), report.total(week));
        assertEquals(reserved, report.rows(week).stream().mapToInt(@@Noun@@ReportRow::reservations).sum());
        assertEquals(13, report.render(week, @@Noun@@ReportFormat.DEFAULT).lines().count());
    }
}
