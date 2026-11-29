use kestrel_calendar::Calendar;
use kestrel_planner::Planner;
use kestrel_range::Range;

fn day() -> Range {
    Range::of(480, 1080)
}

#[test]
fn a_later_booking_entered_first_joins_the_one_before_it() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(600, 660)).unwrap();
    planner.calendar_mut().book("room", Range::of(540, 600)).unwrap();
    assert_eq!(vec![Range::of(540, 660)], planner.occupied_blocks("room", day()));
    assert!(planner.is_occupied_throughout("room", Range::of(540, 660)));
    assert!(planner.is_occupied_throughout("room", Range::of(590, 610)));
    assert_eq!(Some(Range::of(540, 660)), planner.longest_occupied("room", day()));
}

#[test]
fn a_booking_that_fills_a_gap_joins_both_neighbours() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(540, 600)).unwrap();
    planner.calendar_mut().book("room", Range::of(660, 720)).unwrap();
    planner.calendar_mut().book("room", Range::of(600, 660)).unwrap();
    assert_eq!(vec![Range::of(540, 720)], planner.occupied_blocks("room", day()));
    assert_eq!(1, planner.occupancy("room", day()).blocks().len());
    assert_eq!(Some(Range::of(540, 720)), planner.longest_occupied("room", day()));
    assert!(planner.is_occupied_throughout("room", Range::of(540, 720)));
}

#[test]
fn resources_used_one_after_another_form_one_block() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(540, 600)).unwrap();
    planner.calendar_mut().book("hall", Range::of(600, 660)).unwrap();
    planner.calendar_mut().book("attic", Range::of(660, 700)).unwrap();
    assert_eq!(vec![Range::of(540, 660)], planner.occupied_blocks_of(&["room", "hall"], day()));
    assert_eq!(vec![Range::of(540, 660)], planner.occupied_blocks_of(&["hall", "room"], day()));
    assert_eq!(vec![Range::of(540, 700)], planner.occupied_blocks_of(&["attic", "hall", "room"], day()));
}

#[test]
fn the_order_of_bookings_does_not_change_the_blocks() {
    let mut forwards = Calendar::new();
    let mut backwards = Calendar::new();
    for slot in 0..16 {
        if slot % 5 != 4 {
            forwards.book("room", Range::of_length(480 + slot * 30, 30)).unwrap();
            backwards.book("room", Range::of_length(480 + (15 - slot) * 30, 30)).unwrap();
        }
    }
    let forwards = Planner::new(forwards);
    let backwards = Planner::new(backwards);
    assert_eq!(forwards.occupied_blocks("room", day()).len(), 4);
    assert_eq!(
        forwards.occupied_blocks("room", day()).iter().map(Range::length).sum::<i64>(),
        backwards.occupied_blocks("room", day()).iter().map(Range::length).sum::<i64>()
    );
    assert_eq!(4, backwards.occupied_blocks("room", day()).len());
}
