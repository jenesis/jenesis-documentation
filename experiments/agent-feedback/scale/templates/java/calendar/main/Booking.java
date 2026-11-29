package kestrel.calendar;

import kestrel.range.Range;

/** A resource taken for an interval of minutes. */
public record Booking(long id, String resource, Range interval) {
}
