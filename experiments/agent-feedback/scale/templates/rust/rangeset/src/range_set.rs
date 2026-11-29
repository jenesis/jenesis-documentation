use std::fmt;

use kestrel_range::Range;

use super::bounds;

/// An immutable set of whole numbers, held as the ranges that make it up. The ranges are kept in canonical form:
/// in ascending order, without an empty one, and no two of them overlap or touch, so that a set of values has
/// exactly one representation.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct RangeSet {
    starts: Vec<i64>,
    ends: Vec<i64>,
}

impl RangeSet {
    pub const fn empty() -> RangeSet {
        RangeSet { starts: Vec::new(), ends: Vec::new() }
    }

    pub fn of(ranges: &[Range]) -> RangeSet {
        RangeSet::copy_of(ranges.iter().copied())
    }

    pub fn copy_of(ranges: impl IntoIterator<Item = Range>) -> RangeSet {
        let mut set = RangeSet::empty();
        for range in ranges {
            set = set.add(range);
        }
        set
    }

    /// The number of ranges the set is made of.
    pub fn size(&self) -> usize {
        self.starts.len()
    }

    pub fn is_empty(&self) -> bool {
        self.starts.is_empty()
    }

    pub fn get(&self, index: usize) -> Range {
        Range::new(self.starts[index], self.ends[index])
    }

    pub fn ranges(&self) -> Vec<Range> {
        let mut ranges = Vec::with_capacity(self.starts.len());
        for i in 0..self.starts.len() {
            ranges.push(Range::new(self.starts[i], self.ends[i]));
        }
        ranges
    }

    /// The ranges of the set, the lowest first.
    pub fn iter(&self) -> std::vec::IntoIter<Range> {
        self.ranges().into_iter()
    }

    /// The number of values in the set.
    pub fn total_length(&self) -> i64 {
        let mut total = 0;
        for i in 0..self.starts.len() {
            total += self.ends[i] - self.starts[i];
        }
        total
    }

    /// The smallest range that encloses the set; an empty set spans nothing.
    pub fn span(&self) -> Option<Range> {
        if self.is_empty() {
            return None;
        }
        Some(Range::new(self.starts[0], self.ends[self.ends.len() - 1]))
    }

    pub fn contains(&self, value: i64) -> bool {
        let index = bounds::upper(&self.starts, value);
        index >= 1 && value < self.ends[index - 1]
    }

    /// Whether every value of the range is in the set.
    pub fn encloses(&self, range: Range) -> bool {
        if range.is_empty() {
            return true;
        }
        let index = bounds::upper(&self.starts, range.start());
        index >= 1 && range.end() <= self.ends[index - 1]
    }

    /// Whether any value of the range is in the set.
    pub fn intersects(&self, range: Range) -> bool {
        if range.is_empty() {
            return false;
        }
        let index = bounds::upper(&self.ends, range.start());
        index < self.starts.len() && self.starts[index] < range.end()
    }

    /// The set with every value of the range added.
    pub fn add(&self, range: Range) -> RangeSet {
        if range.is_empty() {
            return self.clone();
        }
        let from = bounds::lower(&self.ends, range.start());
        let to = bounds::@@ADD_BOUND@@(&self.starts, range.end());
        let mut start = range.start();
        let mut end = range.end();
        if from < to {
            start = start.min(self.starts[from]);
            end = end.max(self.ends[to - 1]);
        }
        self.splice(from, to, &[start], &[end])
    }

    /// The set without any value of the range.
    pub fn remove(&self, range: Range) -> RangeSet {
        if range.is_empty() {
            return self.clone();
        }
        let from = bounds::upper(&self.ends, range.start());
        let to = bounds::lower(&self.starts, range.end());
        if from >= to {
            return self.clone();
        }
        let before = self.starts[from] < range.start();
        let after = range.end() < self.ends[to - 1];
        let mut new_starts = Vec::with_capacity(2);
        let mut new_ends = Vec::with_capacity(2);
        if before {
            new_starts.push(self.starts[from]);
            new_ends.push(range.start());
        }
        if after {
            new_starts.push(range.end());
            new_ends.push(self.ends[to - 1]);
        }
        self.splice(from, to, &new_starts, &new_ends)
    }

    pub fn union(&self, other: &RangeSet) -> RangeSet {
        if self.is_empty() {
            return other.clone();
        }
        if other.is_empty() {
            return self.clone();
        }
        let mut new_starts: Vec<i64> = Vec::with_capacity(self.starts.len() + other.starts.len());
        let mut new_ends: Vec<i64> = Vec::with_capacity(new_starts.capacity());
        let mut i = 0;
        let mut j = 0;
        while i < self.starts.len() || j < other.starts.len() {
            let mine = j == other.starts.len() || i < self.starts.len() && self.starts[i] <= other.starts[j];
            let (start, end) = if mine { (self.starts[i], self.ends[i]) } else { (other.starts[j], other.ends[j]) };
            if mine {
                i += 1;
            } else {
                j += 1;
            }
            let count = new_starts.len();
            if count > 0 && start @@UNION_COMPARE@@ new_ends[count - 1] {
                new_ends[count - 1] = new_ends[count - 1].max(end);
            } else {
                new_starts.push(start);
                new_ends.push(end);
            }
        }
        RangeSet { starts: new_starts, ends: new_ends }
    }

    pub fn intersection(&self, other: &RangeSet) -> RangeSet {
        let mut new_starts = Vec::with_capacity(self.starts.len() + other.starts.len());
        let mut new_ends = Vec::with_capacity(new_starts.capacity());
        let mut i = 0;
        let mut j = 0;
        while i < self.starts.len() && j < other.starts.len() {
            let from = self.starts[i].max(other.starts[j]);
            let to = self.ends[i].min(other.ends[j]);
            if from < to {
                new_starts.push(from);
                new_ends.push(to);
            }
            if self.ends[i] < other.ends[j] {
                i += 1;
            } else {
                j += 1;
            }
        }
        RangeSet { starts: new_starts, ends: new_ends }
    }

    /// The set without any value of the other set.
    pub fn difference(&self, other: &RangeSet) -> RangeSet {
        let mut result = self.clone();
        for i in 0..other.starts.len() {
            result = result.remove(other.get(i));
        }
        result
    }

    /// The values of the window that are not in the set.
    pub fn complement(&self, window: Range) -> RangeSet {
        let mut new_starts = Vec::with_capacity(self.starts.len() + 1);
        let mut new_ends = Vec::with_capacity(new_starts.capacity());
        let mut cursor = window.start();
        let mut i = bounds::upper(&self.ends, window.start());
        while i < self.starts.len() && self.starts[i] < window.end() {
            if cursor < self.starts[i] {
                new_starts.push(cursor);
                new_ends.push(self.starts[i]);
            }
            cursor = cursor.max(self.ends[i]);
            i += 1;
        }
        if cursor < window.end() {
            new_starts.push(cursor);
            new_ends.push(window.end());
        }
        RangeSet { starts: new_starts, ends: new_ends }
    }

    /// Replaces the ranges from `from` up to, but not including, `to` by the ranges given.
    fn splice(&self, from: usize, to: usize, new_starts: &[i64], new_ends: &[i64]) -> RangeSet {
        let size = self.starts.len() - (to - from) + new_starts.len();
        let mut result_starts = Vec::with_capacity(size);
        let mut result_ends = Vec::with_capacity(size);
        result_starts.extend_from_slice(&self.starts[..from]);
        result_ends.extend_from_slice(&self.ends[..from]);
        result_starts.extend_from_slice(new_starts);
        result_ends.extend_from_slice(new_ends);
        result_starts.extend_from_slice(&self.starts[to..]);
        result_ends.extend_from_slice(&self.ends[to..]);
        RangeSet { starts: result_starts, ends: result_ends }
    }
}

impl IntoIterator for &RangeSet {
    type Item = Range;
    type IntoIter = std::vec::IntoIter<Range>;

    fn into_iter(self) -> Self::IntoIter {
        self.iter()
    }
}

impl fmt::Display for RangeSet {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("{")?;
        for i in 0..self.starts.len() {
            if i > 0 {
                f.write_str(", ")?;
            }
            write!(f, "[{},{})", self.starts[i], self.ends[i])?;
        }
        f.write_str("}")
    }
}
