use std::panic::{AssertUnwindSafe, catch_unwind};

use kestrel_range::{Range, range_format, ranges};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn holds_its_start_but_not_its_end() {
    let range = Range::of(3, 9);
    assert!(range.contains(3));
    assert!(range.contains(8));
    assert!(!range.contains(9));
    assert_eq!(6, range.length());
    assert_eq!(Range::of(3, 9), Range::of_length(3, 6));
    assert!(panics(|| Range::of(9, 3)));
}

#[test]
fn tells_overlapping_from_touching() {
    assert!(Range::of(0, 5).overlaps(Range::of(4, 8)));
    assert!(!Range::of(0, 5).overlaps(Range::of(5, 8)));
    assert!(Range::of(0, 5).touches(Range::of(5, 8)));
    assert!(Range::of(5, 8).touches(Range::of(0, 5)));
    assert!(!Range::of(0, 5).touches(Range::of(6, 8)));
    assert!(!Range::of(0, 5).overlaps(Range::of(2, 2)));
}

#[test]
fn intersects_and_spans() {
    assert_eq!(Range::of(4, 5), Range::of(0, 5).intersection(Range::of(4, 8)));
    assert!(Range::of(0, 5).intersection(Range::of(7, 8)).is_empty());
    assert_eq!(Range::of(0, 8), Range::of(0, 5).span(Range::of(7, 8)));
    assert!(Range::of(0, 8).encloses(Range::of(7, 8)));
    assert!(!Range::of(0, 8).encloses(Range::of(7, 9)));
    assert_eq!(Range::of(10, 15), Range::of(0, 5).shift(10));
}

#[test]
fn agrees_with_a_check_of_every_value() {
    for a in 0..12 {
        for b in a..12 {
            for c in 0..12 {
                for d in c..12 {
                    let first = Range::of(a, b);
                    let second = Range::of(c, d);
                    let mut shared = false;
                    for value in 0..12 {
                        shared |= first.contains(value) && second.contains(value);
                        assert_eq!(
                            first.contains(value) && second.contains(value),
                            first.intersection(second).contains(value)
                        );
                    }
                    assert_eq!(shared, first.overlaps(second));
                }
            }
        }
    }
}

#[test]
fn splits_sorts_and_measures() {
    assert_eq!(vec![Range::of(0, 4), Range::of(4, 8), Range::of(8, 10)], ranges::split(Range::of(0, 10), 4));
    assert_eq!(
        vec![Range::of(1, 2), Range::of(1, 3), Range::of(2, 3)],
        ranges::sorted(&[Range::of(2, 3), Range::of(1, 3), Range::of(1, 2)])
    );
    assert_eq!(Some(Range::of(1, 9)), ranges::span(&[Range::of(4, 9), Range::of(5, 5), Range::of(1, 2)]));
    assert!(ranges::span(&[Range::of(5, 5)]).is_none());
    assert_eq!(Range::of(5, 7), ranges::gap(Range::of(7, 9), Range::of(0, 5)));
    assert!(ranges::gap(Range::of(0, 5), Range::of(5, 9)).is_empty());
    assert!(ranges::any_overlap(&[Range::of(0, 5), Range::of(8, 9), Range::of(4, 6)]));
    assert!(!ranges::any_overlap(&[Range::of(0, 5), Range::of(8, 9), Range::of(5, 8)]));
}

#[test]
fn reads_and_writes_text() {
    assert_eq!(Range::of(3, 9), range_format::parse("[3,9)").unwrap());
    assert_eq!(Range::of(-3, 1000), range_format::parse(" -3..1_000 ").unwrap());
    assert_eq!("3..9", range_format::format(Range::of(3, 9)));
    assert!(range_format::parse("3-9").is_err());
    assert!(range_format::parse("[3,x)").is_err());
    let mut ranges = Vec::new();
    for start in (-500..500_i64).step_by(3) {
        ranges.push(Range::of(start, start + start * start % 17));
    }
    assert_eq!(ranges, range_format::parse_all(&range_format::format_all(&ranges)).unwrap());
}
