use kestrel_range::Range;
use kestrel_rangeset::{range_sets, RangeSet};

#[test]
fn a_range_that_begins_before_the_window_is_not_in_its_complement() {
    let set = RangeSet::of(&[Range::of(0, 30)]);
    assert_eq!(vec![Range::of(30, 50)], set.complement(Range::of(10, 50)).ranges());
    assert_eq!(20, set.complement(Range::of(10, 50)).total_length());
}

#[test]
fn a_window_inside_a_range_has_an_empty_complement() {
    let set = RangeSet::of(&[Range::of(0, 100), Range::of(200, 300)]);
    assert!(set.complement(Range::of(10, 50)).is_empty());
    assert!(set.complement(Range::of(0, 100)).is_empty());
    assert_eq!(vec![Range::of(100, 150)], set.complement(Range::of(99, 150)).ranges());
}

#[test]
fn the_ranges_after_the_first_are_cut_out_as_before() {
    let set = RangeSet::of(&[Range::of(0, 30), Range::of(40, 60), Range::of(90, 120)]);
    assert_eq!(vec![Range::of(30, 40), Range::of(60, 90)], set.complement(Range::of(20, 100)).ranges());
    assert_eq!(vec![Range::of(60, 90)], set.complement(Range::of(41, 90)).ranges());
    assert_eq!(
        vec![Range::of(30, 40), Range::of(60, 90), Range::of(120, 130)],
        set.complement(Range::of(30, 130)).ranges()
    );
}

#[test]
fn coverage_counts_a_range_that_begins_before_the_window() {
    let set = RangeSet::of(&[Range::of(0, 30)]);
    assert!((0.5 - range_sets::coverage(&set, Range::of(20, 40))).abs() <= 1e-12);
    assert!((1.0 - range_sets::coverage(&set, Range::of(5, 25))).abs() <= 1e-12);
}

#[test]
fn the_complement_agrees_with_counting_every_value() {
    let set = RangeSet::of(&[Range::of(3, 9), Range::of(12, 13), Range::of(20, 31), Range::of(33, 40)]);
    for from in 0..45_i64 {
        for to in from..45_i64 {
            let complement = set.complement(Range::of(from, to));
            let mut expected = 0;
            for value in from..to {
                let held = set.contains(value);
                assert_eq!(!held, complement.contains(value), "Value {value} of the window {from} to {to}");
                expected += if held { 0 } else { 1 };
            }
            assert_eq!(expected, complement.total_length());
        }
    }
}
