use std::hash::{DefaultHasher, Hash, Hasher};

use kestrel_range::Range;
use kestrel_rangeset::{RangeSet, RangeSetBuilder};

fn hash_code(set: &RangeSet) -> u64 {
    let mut hasher = DefaultHasher::new();
    set.hash(&mut hasher);
    hasher.finish()
}

#[test]
fn merges_a_range_that_ends_where_another_starts() {
    let set = RangeSet::of(&[Range::of(5, 10)]).add(Range::of(0, 5));
    assert_eq!(vec![Range::of(0, 10)], set.ranges());
    assert_eq!(1, set.size());
    assert!(set.encloses(Range::of(2, 8)));
}

#[test]
fn merges_a_range_that_fills_a_gap_exactly() {
    let set = RangeSetBuilder::new().add_span(0, 5).add_span(10, 15).add_span(5, 10).build();
    assert_eq!(vec![Range::of(0, 15)], set.ranges());
    assert!(set.encloses(Range::of(0, 15)));
}

#[test]
fn the_order_of_additions_does_not_show() {
    let ascending = RangeSet::of(&[Range::of(0, 5), Range::of(5, 10), Range::of(10, 15)]);
    let descending = RangeSet::of(&[Range::of(10, 15), Range::of(5, 10), Range::of(0, 5)]);
    assert_eq!(ascending, descending);
    assert_eq!(hash_code(&ascending), hash_code(&descending));
    assert_eq!("{[0,15)}", descending.to_string());
}

#[test]
fn unions_of_sets_that_meet_are_one_range() {
    let later = RangeSet::of(&[Range::of(20, 30), Range::of(40, 50)]);
    let earlier = RangeSet::of(&[Range::of(10, 20)]);
    assert_eq!(vec![Range::of(10, 30), Range::of(40, 50)], later.union(&earlier).ranges());
    assert_eq!(vec![Range::of(10, 30), Range::of(40, 50)], earlier.union(&later).ranges());
}

#[test]
fn no_two_ranges_touch_after_any_additions_and_removals() {
    let mut set = RangeSet::empty();
    let mut state: u64 = 7;
    for step in 0..5000 {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let range = Range::of_length(((state >> 33) % 120) as i64, ((state >> 20) % 9) as i64);
        set = if (state >> 60) % 4 != 0 { set.add(range) } else { set.remove(range) };
        for index in 1..set.size() {
            assert!(set.get(index - 1).end() < set.get(index).start(), "after step {step}: {set}");
        }
    }
}
