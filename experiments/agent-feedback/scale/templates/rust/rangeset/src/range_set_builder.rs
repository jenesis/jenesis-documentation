use kestrel_range::Range;

use super::RangeSet;

/// Collects additions and removals and builds the set they leave.
#[derive(Debug, Clone)]
pub struct RangeSetBuilder {
    set: RangeSet,
}

impl RangeSetBuilder {
    pub fn new() -> RangeSetBuilder {
        RangeSetBuilder::from(RangeSet::empty())
    }

    /// A builder that starts with the set given.
    pub fn from(initial: RangeSet) -> RangeSetBuilder {
        RangeSetBuilder { set: initial }
    }

    pub fn add(mut self, range: Range) -> RangeSetBuilder {
        self.set = self.set.add(range);
        self
    }

    /// Adds the range from `start` up to `end`.
    pub fn add_span(self, start: i64, end: i64) -> RangeSetBuilder {
        self.add(Range::new(start, end))
    }

    pub fn add_all(mut self, ranges: impl IntoIterator<Item = Range>) -> RangeSetBuilder {
        for range in ranges {
            self.set = self.set.add(range);
        }
        self
    }

    pub fn remove(mut self, range: Range) -> RangeSetBuilder {
        self.set = self.set.remove(range);
        self
    }

    /// Removes the range from `start` up to `end`.
    pub fn remove_span(self, start: i64, end: i64) -> RangeSetBuilder {
        self.remove(Range::new(start, end))
    }

    pub fn build(self) -> RangeSet {
        self.set
    }
}

impl Default for RangeSetBuilder {
    fn default() -> RangeSetBuilder {
        RangeSetBuilder::new()
    }
}
