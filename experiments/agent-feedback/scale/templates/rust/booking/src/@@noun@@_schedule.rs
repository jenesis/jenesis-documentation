//! Writes the reservations of @@nouns@@ as the lines of an agenda.

use super::@@Noun@@Booking;

/// One line per reservation of every @@noun@@, as in `09:00-10:30 name`, in the order of the names.
pub fn agenda(booking: &@@Noun@@Booking) -> Vec<String> {
    let mut lines = Vec::new();
    for @@noun@@ in booking.@@nouns@@() {
        for held in booking.calendar().bookings(@@noun@@.name()) {
            lines.push(format!(
                "{}-{} {}",
                clock(held.interval().start()),
                clock(held.interval().end()),
                @@noun@@.name()
            ));
        }
    }
    lines
}

/// The time of day of a minute counted from midnight, as in `09:05`; a later day starts at 00:00 again.
pub fn clock(minute: i64) -> String {
    let of_day = minute.rem_euclid(1440);
    format!("{}:{}", two(of_day / 60), two(of_day % 60))
}

fn two(value: i64) -> String {
    if value < 10 { format!("0{value}") } else { value.to_string() }
}
