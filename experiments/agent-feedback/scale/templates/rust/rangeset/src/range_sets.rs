//! Operations over range sets.

use kestrel_range::Range;

use super::RangeSet;

pub fn union_all<'a>(sets: impl IntoIterator<Item = &'a RangeSet>) -> RangeSet {
    let mut result = RangeSet::empty();
    for set in sets {
        result = result.union(set);
    }
    result
}

/// The values every one of the sets holds; the empty set where no set is given.
pub fn intersection_all<'a>(sets: impl IntoIterator<Item = &'a RangeSet>) -> RangeSet {
    let mut result: Option<RangeSet> = None;
    for set in sets {
        result = Some(match result {
            None => set.clone(),
            Some(result) => result.intersection(set),
        });
    }
    result.unwrap_or(RangeSet::empty())
}

/// The share of the window that the set covers, from 0 to 1.
pub fn coverage(set: &RangeSet, window: Range) -> f64 {
    if window.is_empty() {
        return 0.0;
    }
    let covered = window.length() - set.complement(window).total_length();
    covered as f64 / window.length() as f64
}

/// The first range of the set that holds at least `length` values, cut to that length. Panics for a length that
/// is not positive.
pub fn first_fit(set: &RangeSet, length: i64) -> Option<Range> {
    if length <= 0 {
        panic!("The length must be positive, not {length}");
    }
    for range in set {
        if range.length() >= length {
            return Some(Range::of_length(range.start(), length));
        }
    }
    None
}

/// The longest range of the set; the earliest of several that are equally long.
pub fn longest(set: &RangeSet) -> Option<Range> {
    let mut longest: Option<Range> = None;
    for range in set {
        if longest.is_none_or(|longest| range.length() > longest.length()) {
            longest = Some(range);
        }
    }
    longest
}
