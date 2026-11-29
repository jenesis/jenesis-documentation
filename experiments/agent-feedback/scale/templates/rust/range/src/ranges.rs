//! Operations over several ranges.

use super::Range;

/// The smallest range that encloses every non-empty range given, if there is one.
pub fn span(ranges: &[Range]) -> Option<Range> {
    let mut span: Option<Range> = None;
    for &range in ranges {
        if !range.is_empty() {
            span = Some(match span {
                None => range,
                Some(span) => span.span(range),
            });
        }
    }
    span
}

pub fn sorted(ranges: &[Range]) -> Vec<Range> {
    let mut sorted = ranges.to_vec();
    sorted.sort();
    sorted
}

/// Cuts a range into consecutive pieces of `step` values; the last piece holds what is left. Panics for a step
/// that is not positive.
pub fn split(range: Range, step: i64) -> Vec<Range> {
    if step <= 0 {
        panic!("The step must be positive, not {step}");
    }
    let mut pieces = Vec::new();
    let mut from = range.start();
    while from < range.end() {
        pieces.push(Range::new(from, (from + step).min(range.end())));
        from += step;
    }
    pieces
}

/// The values between two ranges that neither holds; empty where they touch or overlap.
pub fn gap(first: Range, second: Range) -> Range {
    let (lower, upper) = if first <= second { (first, second) } else { (second, first) };
    if upper.start() <= lower.end() {
        Range::new(lower.end(), lower.end())
    } else {
        Range::new(lower.end(), upper.start())
    }
}

/// Whether any two of the ranges share a value.
pub fn any_overlap(ranges: &[Range]) -> bool {
    let mut reached = i64::MIN;
    for range in sorted(ranges) {
        if range.is_empty() {
            continue;
        }
        if range.start() < reached {
            return true;
        }
        reached = reached.max(range.end());
    }
    false
}
