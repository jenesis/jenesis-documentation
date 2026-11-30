use std::panic::{AssertUnwindSafe, catch_unwind};

use kestrel_calendar::Calendar;
use kestrel_planner::{Planner, SlotRequest};
use kestrel_range::Range;

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn day() -> Range {
    Range::of(480, 1080)
}

#[test]
fn reports_the_blocks_of_use() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(540, 600)).unwrap();
    planner.calendar_mut().book("room", Range::of(600, 690)).unwrap();
    planner.calendar_mut().book("room", Range::of(780, 840)).unwrap();
    assert_eq!(vec![Range::of(540, 690), Range::of(780, 840)], planner.occupied_blocks("room", day()));
    assert_eq!(vec![Range::of(570, 690), Range::of(780, 800)], planner.occupied_blocks("room", Range::of(570, 800)));
    assert!(planner.is_occupied_throughout("room", Range::of(550, 680)));
    assert!(!planner.is_occupied_throughout("room", Range::of(680, 790)));
    assert_eq!(Some(Range::of(540, 690)), planner.longest_occupied("room", day()));
    assert!(planner.longest_occupied("hall", day()).is_none());
}

#[test]
fn reports_the_blocks_of_several_resources_together() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(540, 600)).unwrap();
    planner.calendar_mut().book("room", Range::of(780, 840)).unwrap();
    planner.calendar_mut().book("hall", Range::of(570, 660)).unwrap();
    planner.calendar_mut().book("hall", Range::of(900, 960)).unwrap();
    assert_eq!(
        vec![Range::of(540, 660), Range::of(780, 840), Range::of(900, 960)],
        planner.occupied_blocks_of(&["room", "hall"], day())
    );
    assert_eq!(vec![Range::of(540, 600), Range::of(780, 840)], planner.occupied_blocks_of(&["room", "attic"], day()));
    assert_eq!(Vec::<Range>::new(), planner.occupied_blocks_of(&[], day()));
}

#[test]
fn measures_utilisation() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 630)).unwrap();
    planner.calendar_mut().book("room", Range::of(1000, 1200)).unwrap();
    let occupancy = planner.occupancy("room", day());
    assert_eq!(230, occupancy.occupied());
    assert_eq!(2, occupancy.blocks().len());
    assert!((230.0 / 600.0 - planner.utilisation("room", day())).abs() <= 1e-12);
    assert_eq!(0.0, planner.utilisation("hall", day()));
}

#[test]
fn finds_the_earliest_common_slot() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 600)).unwrap();
    planner.calendar_mut().book("projector", Range::of(570, 660)).unwrap();
    planner.calendar_mut().book("alice", Range::of(690, 720)).unwrap();
    let request = SlotRequest::new(&["room", "projector", "alice"], 45, day());
    assert_eq!(Some(Range::of(720, 765)), planner.earliest_slot(&request));
    assert_eq!(
        Some(Range::of(660, 690)),
        planner.earliest_slot(&SlotRequest::new(&["room", "projector", "alice"], 30, day()))
    );@@PLANNER_WINDOW@@
    assert!(planner.earliest_slot(&SlotRequest::new(&["room"], 500, day())).is_none());
    assert!(panics(|| SlotRequest::new(&[], 30, day())));
    assert!(panics(|| SlotRequest::new(&["room"], 0, day())));
}

#[test]
fn reserves_on_every_resource() {
    let mut planner = Planner::new(Calendar::new());
    planner.calendar_mut().book("room", Range::of(480, 540)).unwrap();
    let booked = planner.reserve_earliest(&SlotRequest::new(&["room", "alice"], 60, day())).unwrap();
    assert_eq!(2, booked.len());
    assert_eq!(Range::of(540, 600), booked[0].interval());
    assert!(!planner.calendar().is_free("alice", Range::of(540, 600)));
    assert!(planner.reserve_earliest(&SlotRequest::new(&["room", "alice"], 600, day())).unwrap().is_empty());
}

#[test]
fn fills_a_day_with_meetings() {
    let mut planner = Planner::new(Calendar::new());
    let people = ["alice", "bob", "carol", "dave", "erin"];
    let mut reserved = 0;
    for round in 0..400 {
        let attendees = [people[round % 5], people[(round % 5 + 1 + round / 5 % 4) % 5]];
        if attendees[0] == attendees[1] {
            continue;
        }
        let request = SlotRequest::new(&attendees, 15 + (round % 4 * 15) as i64, day());
        reserved += if planner.reserve_earliest(&request).unwrap().is_empty() { 0 } else { 1 };
    }
    assert!(reserved > 20, "Only a few meetings were reserved");
    for person in people {
        let utilisation = planner.utilisation(person, day());
        assert!(utilisation > 0.5 && utilisation <= 1.0, "{person} is used {utilisation}");
        let occupied = planner.occupancy(person, day()).occupied();
        let booked: i64 = planner.calendar().bookings(person).iter().map(|booking| booking.interval().length()).sum();
        assert_eq!(occupied, booked);
    }
}
