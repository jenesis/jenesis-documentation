use kestrel_range::Range;
use kestrel_rangeset::{RangeSet, RangeSetBuilder, range_sets};

#[test]
fn keeps_disjoint_ranges_apart_and_in_order() {
    let set = RangeSet::of(&[Range::of(20, 30), Range::of(0, 5), Range::of(8, 12)]);
    assert_eq!(vec![Range::of(0, 5), Range::of(8, 12), Range::of(20, 30)], set.ranges());
    assert_eq!(19, set.total_length());
    assert_eq!(Some(Range::of(0, 30)), set.span());
    assert_eq!(None, RangeSet::empty().span());
}

#[test]
fn merges_overlapping_ranges() {
    let set = RangeSet::of(&[Range::of(0, 5), Range::of(10, 15), Range::of(20, 25)]);
    assert_eq!(vec![Range::of(0, 5), Range::of(8, 17), Range::of(20, 25)], set.add(Range::of(8, 17)).ranges());
    assert_eq!(vec![Range::of(0, 25)], set.add(Range::of(3, 22)).ranges());
    assert_eq!(vec![Range::of(-5, 30)], set.add(Range::of(-5, 30)).ranges());
    assert_eq!(set, set.add(Range::of(11, 14)));
    assert_eq!(set, set.add(Range::of(7, 7)));
}

#[test]
fn merges_a_range_that_continues_the_last() {
    let set = RangeSetBuilder::new().add_span(0, 5).add_span(5, 10).add_span(10, 12).build();
    assert_eq!(vec![Range::of(0, 12)], set.ranges());
    assert_eq!(1, set.size());
}

#[test]
fn removes_from_the_middle_and_the_edges() {
    let set = RangeSet::of(&[Range::of(0, 10), Range::of(20, 30)]);
    assert_eq!(vec![Range::of(0, 3), Range::of(6, 10), Range::of(20, 30)], set.remove(Range::of(3, 6)).ranges());
    assert_eq!(vec![Range::of(0, 8), Range::of(25, 30)], set.remove(Range::of(8, 25)).ranges());
    assert_eq!(vec![Range::of(20, 30)], set.remove(Range::of(0, 10)).ranges());
    assert_eq!(set, set.remove(Range::of(10, 20)));
    assert!(set.remove(Range::of(-1, 31)).is_empty());
}

#[test]
fn answers_membership() {
    let set = RangeSet::of(&[Range::of(0, 10), Range::of(20, 30)]);
    assert!(set.contains(0));
    assert!(!set.contains(10));
    assert!(set.contains(29));
    assert!(set.encloses(Range::of(2, 10)));
    assert!(!set.encloses(Range::of(5, 25)));
    assert!(set.intersects(Range::of(5, 25)));
    assert!(!set.intersects(Range::of(10, 20)));
    assert!(set.intersects(Range::of(29, 40)));
}

#[test]
fn combines_sets() {
    let first = RangeSet::of(&[Range::of(0, 10), Range::of(20, 30)]);
    let second = RangeSet::of(&[Range::of(5, 22), Range::of(40, 50)]);
    assert_eq!(vec![Range::of(0, 30), Range::of(40, 50)], first.union(&second).ranges());
    assert_eq!(vec![Range::of(5, 10), Range::of(20, 22)], first.intersection(&second).ranges());
    assert_eq!(vec![Range::of(0, 5), Range::of(22, 30)], first.difference(&second).ranges());
    assert_eq!(vec![Range::of(10, 20), Range::of(30, 35)], first.complement(Range::of(0, 35)).ranges());
    assert_eq!(first.union(&second), range_sets::union_all([&first, &second]));
    assert_eq!(first.intersection(&second), range_sets::intersection_all([&first, &second]));
}

#[test]
fn measures_and_searches() {
    let set = RangeSet::of(&[Range::of(0, 10), Range::of(20, 50)]);
    assert!((0.8 - range_sets::coverage(&set, Range::of(0, 50))).abs() <= 1e-12);
    assert_eq!(Some(Range::of(20, 35)), range_sets::first_fit(&set, 15));
    assert!(range_sets::first_fit(&set, 31).is_none());
    assert_eq!(Some(Range::of(20, 50)), range_sets::longest(&set));
}

#[test]
fn agrees_with_a_model_of_single_values() {
    let mut model = [false; 240];
    let mut set = RangeSet::empty();
    let mut state: u64 = 42;
    for step in 0..4000 {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let start = ((state >> 33) % 230) as usize;
        let length = ((state >> 20) % 11) as usize;
        let add = (state >> 60) % 3 != 0;
        let range = Range::of_length(start as i64, length as i64);
        set = if add { set.add(range) } else { set.remove(range) };
        for value in start..start + length {
            model[value] = add;
        }
        if step % 16 == 0 {
            let mut total = 0;
            for value in 0..model.len() {
                assert_eq!(model[value], set.contains(value as i64), "value {value} after step {step}");
                total += if model[value] { 1 } else { 0 };
            }
            assert_eq!(total, set.total_length());
            assert_eq!(total, model.len() as i64 - set.complement(Range::of(0, model.len() as i64)).total_length());
        }
    }
}
