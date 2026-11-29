use @@BOOKING_CRATE@@::@@Noun@@Booking;
use kestrel_range::Range;
use kestrel_units_duration::{Duration, DurationUnit};

use super::{@@Noun@@ReportFormat, @@Noun@@ReportRow};

/// Reports how the @@nouns@@ of a booking are used within a window.
#[derive(Debug, Clone, Copy)]
pub struct @@Noun@@Report<'a> {
    booking: &'a @@Noun@@Booking,
}

impl<'a> @@Noun@@Report<'a> {
    pub fn new(booking: &'a @@Noun@@Booking) -> @@Noun@@Report<'a> {
        @@Noun@@Report { booking }
    }

    /// One row per @@noun@@, in the order of the names.
    pub fn rows(&self, window: Range) -> Vec<@@Noun@@ReportRow> {
        let mut rows = Vec::new();
        for @@noun@@ in self.booking.@@nouns@@() {
            let occupancy = self.booking.planner().occupancy(@@noun@@.name(), window);
            rows.push(@@Noun@@ReportRow::new(
                @@noun@@.name(),
                Duration::of(occupancy.occupied(), DurationUnit::Min),
                self.booking
                    .calendar()
                    .bookings(@@noun@@.name())
                    .iter()
                    .filter(|held| held.interval().overlaps(window))
                    .count(),
                occupancy.utilisation(),
            ));
        }
        rows
    }

    /// The time all @@nouns@@ together are reserved within the window.
    pub fn total(&self, window: Range) -> Duration {
        let mut total = Duration::ZERO;
        for row in self.rows(window) {
            total = total.plus(row.reserved());
        }
        total
    }

    /// The report as text: a line per @@noun@@ and a last line with the total.
    pub fn render(&self, window: Range, format: &@@Noun@@ReportFormat) -> String {
        let mut text = String::new();
        for row in self.rows(window) {
            text.push_str(&format.line(&row));
            text.push('\n');
        }
        text.push_str("total ");
        text.push_str(&self.total(window).format(format.unit(), format.decimals()));
        text.push('\n');
        text
    }
}
