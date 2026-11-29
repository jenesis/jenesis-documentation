//! Answers questions about a calendar: when resources are taken, and when they are free together.

mod occupancy;
mod planner;
mod slot_request;

pub use occupancy::Occupancy;
pub use planner::Planner;
pub use slot_request::SlotRequest;
