package @@PKG@@;

import java.util.ArrayList;
import java.util.List;
import kestrel.calendar.Booking;

/** Writes the reservations of @@nouns@@ as the lines of an agenda. */
public final class @@Noun@@Schedule {

    private @@Noun@@Schedule() {
    }

    /** One line per reservation of every @@noun@@, as in {@code 09:00-10:30 name}, in the order of the names. */
    public static List<String> agenda(@@Noun@@Booking booking) {
        List<String> lines = new ArrayList<>();
        for (@@Noun@@ @@noun@@ : booking.@@nouns@@()) {
            for (Booking held : booking.calendar().bookings(@@noun@@.name())) {
                lines.add(clock(held.interval().start()) + "-" + clock(held.interval().end()) + " " + @@noun@@.name());
            }
        }
        return lines;
    }

    /** The time of day of a minute counted from midnight, as in {@code 09:05}; a later day starts at 00:00 again. */
    public static String clock(long minute) {
        long ofDay = Math.floorMod(minute, 1440);
        return two(ofDay / 60) + ":" + two(ofDay % 60);
    }

    private static String two(long value) {
        return value < 10 ? "0" + value : Long.toString(value);
    }
}
