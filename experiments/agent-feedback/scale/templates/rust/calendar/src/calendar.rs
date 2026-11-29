use std::collections::BTreeMap;

use kestrel_range::Range;
use kestrel_rangeset::RangeSet;

use super::{Booking, ConflictError};

static NEVER: RangeSet = RangeSet::empty();

/// The bookings of a number of resources. Time is counted in minutes from an origin the caller chooses, and an
/// interval holds its first minute but not its last, so that a booking may start in the minute another one ends.
#[derive(Debug, Clone)]
pub struct Calendar {
    busy: BTreeMap<String, RangeSet>,
    bookings: BTreeMap<i64, Booking>,
    next_id: i64,
}

impl Calendar {
    pub fn new() -> Calendar {
        Calendar { busy: BTreeMap::new(), bookings: BTreeMap::new(), next_id: 1 }
    }

    /// Takes the resource for the interval, or answers with a [`ConflictError`] where it is taken already. Panics
    /// for an empty interval.
    pub fn book(&mut self, resource: &str, interval: Range) -> Result<Booking, ConflictError> {
        if interval.is_empty() {
            panic!("A booking needs at least a minute");
        }
        let taken = self.busy(resource);
        if taken.intersects(interval) {
            return Err(ConflictError::new(resource, interval));
        }
        let taken = taken.add(interval);
        let booking = Booking::new(self.next_id, resource, interval);
        self.next_id += 1;
        self.busy.insert(resource.to_string(), taken);
        self.bookings.insert(booking.id(), booking.clone());
        Ok(booking)
    }

    /// Gives the booking up. Answers whether it was held.
    pub fn cancel(&mut self, booking: &Booking) -> bool {
        if self.bookings.get(&booking.id()) != Some(booking) {
            return false;
        }
        self.bookings.remove(&booking.id());
        let left = self.busy(booking.resource()).remove(booking.interval());
        if left.is_empty() {
            self.busy.remove(booking.resource());
        } else {
            self.busy.insert(booking.resource().to_string(), left);
        }
        true
    }

    /// The minutes the resource is taken.
    pub fn busy(&self, resource: &str) -> &RangeSet {
        self.busy.get(resource).unwrap_or(&NEVER)
    }

    /// The minutes of the window in which the resource is not taken.
    pub fn free(&self, resource: &str, window: Range) -> RangeSet {
        self.busy(resource).complement(window)
    }

    pub fn is_free(&self, resource: &str, interval: Range) -> bool {
        !self.busy(resource).intersects(interval)
    }

    /// Whether the resource is taken in every minute of the interval.
    pub fn is_busy_throughout(&self, resource: &str, interval: Range) -> bool {
        self.busy(resource).encloses(interval)
    }

    /// The bookings of the resource, the earliest first.
    pub fn bookings(&self, resource: &str) -> Vec<Booking> {
        let mut held = Vec::new();
        for booking in self.bookings.values() {
            if booking.resource() == resource {
                held.push(booking.clone());
            }
        }
        held.sort_by_key(Booking::interval);
        held
    }

    pub fn count(&self) -> usize {
        self.bookings.len()
    }

    /// The resources that hold a booking, in the order of their names.
    pub fn resources(&self) -> Vec<&str> {
        self.busy.keys().map(String::as_str).collect()
    }
}

impl Default for Calendar {
    fn default() -> Calendar {
        Calendar::new()
    }
}
