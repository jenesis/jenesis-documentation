package @@PKG@@;

import kestrel.units.duration.Duration;

/** One line of a report: a @@noun@@, the time it was reserved, in how many reservations, and the share of the window. */
public record @@Noun@@ReportRow(String name, Duration reserved, int reservations, double utilisation) {
}
