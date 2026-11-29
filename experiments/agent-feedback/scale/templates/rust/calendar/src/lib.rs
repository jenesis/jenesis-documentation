//! The bookings of resources, by the minute.

mod booking;
mod calendar;
mod conflict_error;

pub use booking::Booking;
pub use calendar::Calendar;
pub use conflict_error::ConflictError;
