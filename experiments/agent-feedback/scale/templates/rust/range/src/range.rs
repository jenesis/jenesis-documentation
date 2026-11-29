use std::fmt;

/// A half-open interval of whole numbers: every value from `start` up to, but not including, `end`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Range {
    start: i64,
    end: i64,
}

impl Range {
    /// The range from `start` up to `end`. Panics for a range that ends before it starts.
    pub fn new(start: i64, end: i64) -> Range {
        if end < start {
            panic!("A range cannot end before it starts: {start}..{end}");
        }
        Range { start, end }
    }

    pub fn of(start: i64, end: i64) -> Range {
        Range::new(start, end)
    }

    pub fn of_length(start: i64, length: i64) -> Range {
        Range::new(start, start.checked_add(length).expect("The range ends beyond the largest number"))
    }

    pub fn start(&self) -> i64 {
        self.start
    }

    pub fn end(&self) -> i64 {
        self.end
    }

    pub fn is_empty(&self) -> bool {
        self.start == self.end
    }

    pub fn length(&self) -> i64 {
        self.end - self.start
    }

    pub fn contains(&self, value: i64) -> bool {
        self.start <= value && value < self.end
    }

    /// Whether every value of `other` is a value of this range. An empty range is enclosed by any range.
    pub fn encloses(&self, other: Range) -> bool {
        other.is_empty() || self.start <= other.start && other.end <= self.end
    }

    /// Whether the two ranges share a value.
    pub fn overlaps(&self, other: Range) -> bool {
        !self.is_empty() && !other.is_empty() && self.start < other.end && other.start < self.end
    }

    /// Whether the two ranges share a value or meet end to start, so that together they form one range.
    pub fn touches(&self, other: Range) -> bool {
        self.start <= other.end && other.start <= self.end
    }

    /// The values both ranges hold; an empty range where they hold none.
    pub fn intersection(&self, other: Range) -> Range {
        let from = self.start.max(other.start);
        let to = self.end.min(other.end);
        if to <= from { Range::new(from, from) } else { Range::new(from, to) }
    }

    /// The smallest range that encloses both.
    pub fn span(&self, other: Range) -> Range {
        Range::new(self.start.min(other.start), self.end.max(other.end))
    }

    pub fn shift(&self, delta: i64) -> Range {
        const BEYOND: &str = "The range is shifted beyond the largest number";
        Range::new(self.start.checked_add(delta).expect(BEYOND), self.end.checked_add(delta).expect(BEYOND))
    }
}

impl fmt::Display for Range {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "[{},{})", self.start, self.end)
    }
}
