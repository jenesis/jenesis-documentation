use std::panic::{AssertUnwindSafe, catch_unwind};

use kestrel_calendar::Calendar;
use kestrel_range::Range;

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn books_and_refuses_what_is_taken() {
    let mut calendar = Calendar::new();
    let morning = calendar.book("room", Range::of(540, 600)).unwrap();
    assert_eq!("room", morning.resource());
    let conflict = calendar.book("room", Range::of(590, 620)).unwrap_err();
    assert_eq!(Range::of(590, 620), conflict.interval());
    assert_eq!("room", conflict.resource());
    calendar.book("hall", Range::of(590, 620)).unwrap();
    assert!(panics(|| calendar.book("room", Range::of(700, 700))));
    assert_eq!(2, calendar.count());
    assert_eq!(vec!["hall", "room"], calendar.resources());
}

#[test]
fn a_booking_may_start_where_another_ends() {
    let mut calendar = Calendar::new();
    calendar.book("room", Range::of(540, 600)).unwrap();
    calendar.book("room", Range::of(600, 660)).unwrap();
    assert!(calendar.is_busy_throughout("room", Range::of(540, 660)));
    assert!(!calendar.is_busy_throughout("room", Range::of(540, 661)));
    assert!(!calendar.is_free("room", Range::of(659, 700)));
    assert!(calendar.is_free("room", Range::of(660, 700)));
}

#[test]
fn cancelling_frees_the_interval() {
    let mut calendar = Calendar::new();
    let first = calendar.book("room", Range::of(540, 600)).unwrap();
    let second = calendar.book("room", Range::of(630, 690)).unwrap();
    assert!(calendar.cancel(&first));
    assert!(!calendar.cancel(&first));
    assert!(calendar.is_free("room", Range::of(540, 600)));
    assert_eq!(vec![second.clone()], calendar.bookings("room"));
    assert!(calendar.cancel(&second));
    assert!(calendar.resources().is_empty());
}

#[test]
fn lists_free_time_in_a_window() {
    let mut calendar = Calendar::new();
    calendar.book("room", Range::of(540, 600)).unwrap();
    calendar.book("room", Range::of(720, 780)).unwrap();
    assert_eq!(
        vec![Range::of(480, 540), Range::of(600, 720), Range::of(780, 1020)],
        calendar.free("room", Range::of(480, 1020)).ranges()
    );
    assert_eq!(vec![Range::of(480, 1020)], calendar.free("hall", Range::of(480, 1020)).ranges());@@CALENDAR_WINDOW@@
}

#[test]
fn keeps_many_resources_apart() {
    let mut calendar = Calendar::new();
    for resource in 0..40_i64 {
        for slot in 0..60_i64 {
            let start = slot * 30 + if slot % 2 == 0 { 0 } else { resource % 7 };
            calendar.book(&format!("r{resource}"), Range::of(start, slot * 30 + 25)).unwrap();
        }
    }
    assert_eq!(2400, calendar.count());
    for resource in 0..40 {
        let held = calendar.bookings(&format!("r{resource}"));
        assert_eq!(60, held.len());
        for slot in 1..60 {
            assert!(held[slot - 1].interval().end() <= held[slot].interval().start());
        }
        assert_eq!(60, calendar.busy(&format!("r{resource}")).size());
    }
}
