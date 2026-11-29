use kestrel_calendar::{Booking, Calendar, ConflictError};
use kestrel_range::Range;
use kestrel_rangeset::{RangeSet, range_sets};

use super::{Occupancy, SlotRequest};

/// Answers questions about the calendar it holds: when resources are taken, and when they are free together.
#[derive(Debug, Clone)]
pub struct Planner {
    calendar: Calendar,
}

impl Planner {
    pub fn new(calendar: Calendar) -> Planner {
        Planner { calendar }
    }

    pub fn calendar(&self) -> &Calendar {
        &self.calendar
    }

    /// The calendar, to book and to cancel in.
    pub fn calendar_mut(&mut self) -> &mut Calendar {
        &mut self.calendar
    }

    /// The blocks of uninterrupted use of the resource within the window, the earliest first.
    pub fn occupied_blocks(&self, resource: &str, window: Range) -> Vec<Range> {
        self.calendar.busy(resource).intersection(&RangeSet::of(&[window])).ranges()
    }

    /// The blocks of the window in which at least one of the resources is in use, the earliest first.
    pub fn occupied_blocks_of(&self, resources: &[&str], window: Range) -> Vec<Range> {
        let mut busy = Vec::new();
        for resource in resources {
            busy.push(self.calendar.busy(resource));
        }
        range_sets::union_all(busy).intersection(&RangeSet::of(&[window])).ranges()
    }

    /// Whether the resource is in use in every minute of the interval.
    pub fn is_occupied_throughout(&self, resource: &str, interval: Range) -> bool {
        self.calendar.is_busy_throughout(resource, interval)
    }

    /// The longest block of uninterrupted use of the resource within the window.
    pub fn longest_occupied(&self, resource: &str, window: Range) -> Option<Range> {
        range_sets::longest(&self.calendar.busy(resource).intersection(&RangeSet::of(&[window])))
    }

    pub fn occupancy(&self, resource: &str, window: Range) -> Occupancy {
        let blocks = self.occupied_blocks(resource, window);
        let mut occupied = 0;
        for block in &blocks {
            occupied += block.length();
        }
        Occupancy::new(resource, window, blocks, occupied)
    }

    pub fn utilisation(&self, resource: &str, window: Range) -> f64 {
        self.occupancy(resource, window).utilisation()
    }

    /// The earliest interval of the requested duration in which every requested resource is free.
    pub fn earliest_slot(&self, request: &SlotRequest) -> Option<Range> {
        let mut free = Vec::new();
        for resource in request.resources() {
            free.push(self.calendar.free(resource, request.window()));
        }
        range_sets::first_fit(&range_sets::intersection_all(&free), request.duration())
    }

    /// Books the earliest slot of the request on every resource it names; nothing is booked where there is none.
    pub fn reserve_earliest(&mut self, request: &SlotRequest) -> Result<Vec<Booking>, ConflictError> {
        let slot = self.earliest_slot(request);
        let mut booked = Vec::new();
        if let Some(slot) = slot {
            for resource in request.resources() {
                booked.push(self.calendar.book(resource, slot)?);
            }
        }
        Ok(booked)
    }
}
