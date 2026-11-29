use std::collections::BTreeMap;

use kestrel_calendar::{Booking, Calendar, ConflictError};
use kestrel_planner::{Planner, SlotRequest};
use kestrel_range::Range;

use super::@@Noun@@;

/// Reserves @@nouns@@ in slots of @@SLOT@@ minutes.
#[derive(Debug, Clone)]
pub struct @@Noun@@Booking {
    planner: Planner,
    @@nouns@@: BTreeMap<String, @@Noun@@>,
}

impl @@Noun@@Booking {
    /// The length of a slot in minutes; every reservation starts on a slot and takes a whole number of them.
    pub const SLOT: i64 = @@SLOT@@;

    pub fn new() -> @@Noun@@Booking {
        @@Noun@@Booking { planner: Planner::new(Calendar::new()), @@nouns@@: BTreeMap::new() }
    }

    /// Adds a @@noun@@. Panics where there is one of the name already.
    pub fn add(&mut self, name: &str, capacity: i32) -> @@Noun@@ {
        let @@noun@@ = @@Noun@@::new(name, capacity);
        if self.@@nouns@@.contains_key(name) {
            panic!("There is a @@noun@@ named {name} already");
        }
        self.@@nouns@@.insert(name.to_string(), @@noun@@.clone());
        @@noun@@
    }

    /// The @@nouns@@, in the order of their names.
    pub fn @@nouns@@(&self) -> Vec<@@Noun@@> {
        self.@@nouns@@.values().cloned().collect()
    }

    /// Reserves a @@noun@@ from the minute `start` for a number of slots. Panics where there is no @@noun@@ of the
    /// name, where the start is not on a slot, and for less than one slot.
    pub fn reserve(&mut self, name: &str, start: i64, slots: i32) -> Result<Booking, ConflictError> {
        if !self.@@nouns@@.contains_key(name) {
            panic!("There is no @@noun@@ named {name}");
        }
        if start % Self::SLOT != 0 {
            panic!("A reservation starts on a slot of {} minutes, not at {start}", Self::SLOT);
        }
        if slots < 1 {
            panic!("A reservation takes at least one slot");
        }
        self.planner.calendar_mut().book(name, Range::of_length(start, i64::from(slots) * Self::SLOT))
    }

    /// Reserves the earliest free interval of the given number of slots in the window. Of the @@nouns@@ that take
    /// at least `capacity` @@CAPACITY_OF@@ and are free that early, the smallest is chosen.
    pub fn reserve_first_available(&mut self, slots: i32, window: Range, capacity: i32) -> Option<Booking> {
        let first = ceil_div(window.start(), Self::SLOT) * Self::SLOT;
        let aligned = Range::of(first, first.max(window.end().div_euclid(Self::SLOT) * Self::SLOT));
        let mut candidates = Vec::new();
        for @@noun@@ in self.@@nouns@@.values() {
            if @@noun@@.capacity() >= capacity {
                candidates.push(@@noun@@);
            }
        }
        candidates.sort_by(|a, b| a.capacity().cmp(&b.capacity()).then_with(|| a.name().cmp(b.name())));
        let mut chosen: Option<(&@@Noun@@, Range)> = None;
        for candidate in candidates {
            let slot = self.first_aligned_slot(candidate.name(), i64::from(slots) * Self::SLOT, aligned);
            if let Some(slot) = slot
                && chosen.is_none_or(|(_, earliest)| slot.start() < earliest.start())
            {
                chosen = Some((candidate, slot));
            }
        }
        let (name, earliest) = chosen.map(|(chosen, earliest)| (chosen.name().to_string(), earliest))?;
        Some(self.planner.calendar_mut().book(&name, earliest).expect("the slot was found free"))
    }

    pub fn release(&mut self, booking: &Booking) -> bool {
        self.planner.calendar_mut().cancel(booking)
    }

    /// The blocks of uninterrupted use of a @@noun@@ within the window.
    pub fn occupied(&self, name: &str, window: Range) -> Vec<Range> {
        self.planner.occupied_blocks(name, window)
    }

    /// The share of the window that the @@nouns@@ are reserved, averaged over all of them.
    pub fn utilisation(&self, window: Range) -> f64 {
        if self.@@nouns@@.is_empty() {
            return 0.0;
        }
        let mut total = 0.0;
        for name in self.@@nouns@@.keys() {
            total += self.planner.utilisation(name, window);
        }
        total / self.@@nouns@@.len() as f64
    }

    pub fn calendar(&self) -> &Calendar {
        self.planner.calendar()
    }

    pub fn planner(&self) -> &Planner {
        &self.planner
    }

    fn first_aligned_slot(&self, name: &str, duration: i64, window: Range) -> Option<Range> {
        for free in &self.calendar().free(name, window) {
            let start = ceil_div(free.start(), Self::SLOT) * Self::SLOT;
            if start + duration <= free.end() {
                return Some(Range::of_length(start, duration));
            }
        }
        // The planner is asked last: it answers for a window that no slot boundary cuts.
        self.planner
            .earliest_slot(&SlotRequest::new(&[name], duration, window))
            .filter(|slot| slot.start() % Self::SLOT == 0)
    }
}

impl Default for @@Noun@@Booking {
    fn default() -> @@Noun@@Booking {
        @@Noun@@Booking::new()
    }
}

/// The smallest whole number that is not less than the quotient, for a positive divisor.
fn ceil_div(dividend: i64, divisor: i64) -> i64 {
    -(-dividend).div_euclid(divisor)
}
