use kestrel_calendar::Calendar;
use kestrel_planner::{Planner, SlotRequest};
use kestrel_range::Range;

#[test]
fn a_slot_starts_after_a_booking_that_is_running_when_the_window_opens() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 570)).unwrap();
    let request = SlotRequest::new(&["room"], 30, Range::of(540, 720));
    assert_eq!(Some(Range::of(570, 600)), planner.earliest_slot(&request));
    assert_eq!(vec![Range::of(570, 720)], planner.calendar().free("room", Range::of(540, 720)).ranges());
}

#[test]
fn reserves_after_a_booking_that_is_running_when_the_window_opens() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 570)).unwrap();
    let booked = planner.reserve_earliest(&SlotRequest::new(&["alice", "room"], 30, Range::of(540, 720))).unwrap();
    assert_eq!(2, booked.len());
    assert_eq!(Range::of(570, 600), booked[0].interval());
    assert_eq!(Range::of(570, 600), booked[1].interval());
    assert_eq!(3, planner.calendar().count());
    assert!(!planner.calendar().is_free("alice", Range::of(570, 600)));
    assert!(planner.calendar().is_free("alice", Range::of(540, 570)));
}

#[test]
fn there_is_no_slot_in_a_window_that_a_booking_covers() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 720)).unwrap();
    assert!(planner.earliest_slot(&SlotRequest::new(&["room"], 15, Range::of(540, 660))).is_none());
    assert!(planner.reserve_earliest(&SlotRequest::new(&["room", "alice"], 15, Range::of(540, 660))).unwrap().is_empty());
    assert_eq!(1, planner.calendar().count());
}

#[test]
fn several_resources_are_busy_when_the_window_opens() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(500, 560)).unwrap();
    planner.calendar_mut().book("hall", Range::of(520, 590)).unwrap();
    planner.calendar_mut().book("alice", Range::of(600, 615)).unwrap();
    let request = SlotRequest::new(&["room", "hall", "alice"], 60, Range::of(540, 700));
    assert_eq!(Some(Range::of(615, 675)), planner.earliest_slot(&request));
    assert_eq!(
        Some(Range::of(590, 600)),
        planner.earliest_slot(&SlotRequest::new(&["room", "hall", "alice"], 10, Range::of(540, 700)))
    );
}
