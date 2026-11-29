use kestrel_range::Range;
use kestrel_rangeset::{RangeSet, range_sets};

use super::{@@Kind@@ExhaustedError, @@Kind@@Usage};

/// Hands out runs of consecutive @@things@@ between [`FIRST`](Self::FIRST) and [`LIMIT`](Self::LIMIT), the lowest
/// free run first.
#[derive(Debug, Clone)]
pub struct @@Kind@@Allocator {
    used: RangeSet,
}

impl @@Kind@@Allocator {
    /// The first of the @@things@@ that can be handed out.
    pub const FIRST: i64 = @@FIRST@@;
    /// The end of the @@things@@: the first that cannot be handed out.
    pub const LIMIT: i64 = @@LIMIT@@;
    /// Every run starts on a multiple of this.
    pub const ALIGNMENT: i64 = @@ALIGNMENT@@;

    pub fn new() -> @@Kind@@Allocator {
        @@Kind@@Allocator { used: RangeSet::empty() }
    }

    /// Hands out the lowest run of `count` free @@things@@. Panics for a count below one.
    pub fn allocate(&mut self, count: i64) -> Result<Range, @@Kind@@ExhaustedError> {
        if count < 1 {
            panic!("At least one of the @@things@@ is asked for, not {count}");
        }
        for free in &self.used.complement(all()) {
            let start = ceil_div(free.start(), Self::ALIGNMENT) * Self::ALIGNMENT;
            if start + count <= free.end() {
                let run = Range::of_length(start, count);
                self.used = self.used.add(run);
                return Ok(run);
            }
        }
        Err(@@Kind@@ExhaustedError::new(count, self.available()))
    }

    /// Takes the run named, and answers whether all of it was free.
    pub fn reserve(&mut self, run: Range) -> bool {
        if !all().encloses(run) || self.used.intersects(run) {
            return false;
        }
        self.used = self.used.add(run);
        true
    }

    /// Gives a run back, wholly or in part; what was not handed out stays as it is.
    pub fn release(&mut self, run: Range) {
        self.used = self.used.remove(run);
    }

    pub fn is_allocated(&self, value: i64) -> bool {
        self.used.contains(value)
    }

    pub fn used(&self) -> i64 {
        self.used.total_length()
    }

    pub fn available(&self) -> i64 {
        all().length() - self.used.total_length()
    }

    pub fn usage(&self) -> @@Kind@@Usage {
        let free = self.used.complement(all());
        @@Kind@@Usage::new(
            self.used(),
            self.available(),
            free.size(),
            range_sets::longest(&free).map(|run| run.length()).unwrap_or(0),
        )
    }
}

impl Default for @@Kind@@Allocator {
    fn default() -> @@Kind@@Allocator {
        @@Kind@@Allocator::new()
    }
}

/// All the @@things@@ there are.
fn all() -> Range {
    Range::of(@@Kind@@Allocator::FIRST, @@Kind@@Allocator::LIMIT)
}

/// The smallest whole number that is not less than the quotient, for a positive divisor.
fn ceil_div(dividend: i64, divisor: i64) -> i64 {
    -(-dividend).div_euclid(divisor)
}
