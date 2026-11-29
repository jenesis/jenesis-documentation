use std::panic::{AssertUnwindSafe, catch_unwind};

use @@BOOKING_CRATE@@::@@Noun@@Booking;
use kestrel_range::Range;
use @@CRATE@@::{@@Noun@@Report, @@Noun@@ReportFormat, @@Noun@@ReportRow};
use kestrel_units_duration::{Duration, DurationUnit};

const SLOT: i64 = @@Noun@@Booking::SLOT;

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn day() -> Range {
    Range::of(0, 48 * SLOT)
}

#[test]
fn counts_reserved_time_per_@@noun@@() {
    let mut booking = @@Noun@@Booking::new();
    booking.add("@@A@@", 2);
    booking.add("@@B@@", 6);
    booking.reserve("@@A@@", 0, 6).unwrap();
    booking.reserve("@@A@@", 12 * SLOT, 6).unwrap();
    booking.reserve("@@B@@", 46 * SLOT, 4).unwrap();
    let rows = @@Noun@@Report::new(&booking).rows(day());
    assert_eq!(2, rows.len());
    assert_eq!(@@Noun@@ReportRow::new("@@A@@", Duration::of(12 * SLOT, DurationUnit::Min), 2, 0.25), rows[0]);
    assert_eq!(Duration::of(2 * SLOT, DurationUnit::Min), rows[1].reserved());
    assert_eq!(1, rows[1].reservations());
    assert_eq!(Duration::of(14 * SLOT, DurationUnit::Min), @@Noun@@Report::new(&booking).total(day()));
}

#[test]
fn writes_a_line_per_@@noun@@_and_a_total() {
    let mut booking = @@Noun@@Booking::new();
    booking.add("@@A@@", 2);
    booking.reserve("@@A@@", 0, 12).unwrap();
    let text = @@Noun@@Report::new(&booking).render(day(), &@@Noun@@ReportFormat::new(DurationUnit::Min, 0, 8));
    let name = if "@@A@@".len() >= 8 { "@@A@@"[..8].to_string() } else { "@@A@@".to_string() + &" ".repeat(8 - "@@A@@".len()) };
    let minutes = format!("{} min", 12 * SLOT);
    assert_eq!(format!("{name} {}{minutes}   1  25.0%\ntotal {minutes}\n", " ".repeat(10 - minutes.len())), text);
    assert!(@@Noun@@Report::new(&booking).render(day(), &@@Noun@@ReportFormat::DEFAULT).contains(" @@REPORT_SYMBOL@@\n"));
}

#[test]
fn writes_percentages() {
    assert_eq!("0.0%", @@Noun@@ReportFormat::percent(0.0));
    assert_eq!("12.5%", @@Noun@@ReportFormat::percent(0.125));
    assert_eq!("100.0%", @@Noun@@ReportFormat::percent(1.0));
    assert_eq!("33.3%", @@Noun@@ReportFormat::percent(1.0 / 3.0));
    assert!(panics(|| @@Noun@@ReportFormat::new(DurationUnit::Min, 0, 0)));
}

#[test]
fn reports_a_busy_week() {
    let mut booking = @@Noun@@Booking::new();
    for index in 0..12_u8 {
        booking.add(&format!("@@A@@-{}", (b'a' + index) as char), 1 + i32::from(index));
    }
    let week = Range::of(0, 7 * 48 * SLOT);
    let mut reserved = 0;
    let mut slots: i64 = 0;
    for request in 0..900 {
        let length = 1 + request % 4;
        if booking.reserve_first_available(length, week, 1 + request % 12).is_some() {
            reserved += 1;
            slots += i64::from(length);
        }
    }
    let report = @@Noun@@Report::new(&booking);
    assert_eq!(Duration::of(slots * SLOT, DurationUnit::Min), report.total(week));
    assert_eq!(reserved, report.rows(week).iter().map(@@Noun@@ReportRow::reservations).sum::<usize>());
    assert_eq!(13, report.render(week, &@@Noun@@ReportFormat::DEFAULT).lines().count());
}
