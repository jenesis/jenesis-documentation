use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Noun@@Booking, @@noun@@_schedule};
use kestrel_range::Range;

const SLOT: i64 = @@Noun@@Booking::SLOT;

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn day() -> Range {
    Range::of(480, 480 + 40 * SLOT)
}

fn three() -> @@Noun@@Booking {
    let mut booking = @@Noun@@Booking::new();
    booking.add("@@A@@", 2);
    booking.add("@@B@@", 6);
    booking.add("@@C@@", 12);
    booking
}

#[test]
fn reserves_whole_slots() {
    let mut booking = three();
    let held = booking.reserve("@@A@@", 480, 3).unwrap();
    assert_eq!(Range::of(480, 480 + 3 * SLOT), held.interval());
    assert!(booking.reserve("@@A@@", 480 + SLOT, 1).is_err());
    assert!(panics(|| booking.reserve("@@A@@", 481, 1)));
    assert!(panics(|| booking.reserve("@@A@@", 480, 0)));
    assert!(panics(|| booking.reserve("nowhere", 480, 1)));
    assert!(panics(|| booking.add("@@A@@", 4)));
    assert_eq!(3, booking.@@nouns@@().len());
}

#[test]
fn chooses_the_smallest_that_is_free_earliest() {
    let mut booking = three();
    assert_eq!("@@B@@", booking.reserve_first_available(2, day(), 4).unwrap().resource());
    assert_eq!("@@C@@", booking.reserve_first_available(2, day(), 4).unwrap().resource());
    let third = booking.reserve_first_available(2, day(), 4).unwrap();
    assert_eq!("@@B@@", third.resource());
    assert_eq!(480 + 2 * SLOT, third.interval().start());
    assert_eq!(None, booking.reserve_first_available(2, day(), 13));
    assert_eq!(None, booking.reserve_first_available(41, day(), 1));
}

#[test]
fn aligns_a_window_to_slots() {
    let mut booking = three();
    let held = booking.reserve_first_available(1, Range::of(481, 480 + 5 * SLOT + 1), 1).unwrap();
    assert_eq!(480 + SLOT, held.interval().start());
    assert_eq!(0, held.interval().start() % SLOT);
}

#[test]
fn releasing_makes_room_again() {
    let mut booking = three();
    let first = booking.reserve("@@A@@", 480, 2).unwrap();
    booking.reserve("@@A@@", 480 + 4 * SLOT, 2).unwrap();
    assert!(booking.release(&first));
    assert!(!booking.release(&first));
    assert_eq!(vec![Range::of(480 + 4 * SLOT, 480 + 6 * SLOT)], booking.occupied("@@A@@", day()));
    assert!((2.0 / 40.0 / 3.0 - booking.utilisation(day())).abs() <= 1e-12);
}

#[test]
fn fills_the_day() {
    let mut booking = three();
    let mut reserved = 0;
    for request in 0..300 {
        reserved += if booking.reserve_first_available(1 + request % 3, day(), 1 + request % 12).is_some() { 1 } else { 0 };
    }
    assert!(reserved >= 40, "Only {reserved} reservations");
    assert!(booking.utilisation(day()) > 0.8);
    assert_eq!(reserved, @@noun@@_schedule::agenda(&booking).len());
    assert_eq!(reserved, booking.calendar().count());
}

#[test]
fn writes_an_agenda() {
    let mut booking = three();
    booking.reserve("@@B@@", 540, 1).unwrap();
    booking.reserve("@@A@@", 0, 1).unwrap();
    assert_eq!(format!("00:00-{} @@A@@", @@noun@@_schedule::clock(SLOT)), @@noun@@_schedule::agenda(&booking)[0]);
    assert_eq!(format!("09:00-{} @@B@@", @@noun@@_schedule::clock(540 + SLOT)), @@noun@@_schedule::agenda(&booking)[1]);
    assert_eq!("23:59", @@noun@@_schedule::clock(-1));
    assert_eq!("00:05", @@noun@@_schedule::clock(1445));
}
