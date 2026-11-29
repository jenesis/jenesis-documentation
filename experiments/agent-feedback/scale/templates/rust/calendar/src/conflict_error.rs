use std::error::Error;
use std::fmt;

use kestrel_range::Range;

/// Tells that an interval cannot be booked because the resource is taken during some of it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ConflictError {
    resource: String,
    interval: Range,
}

impl ConflictError {
    pub fn new(resource: impl Into<String>, interval: Range) -> ConflictError {
        ConflictError { resource: resource.into(), interval }
    }

    pub fn resource(&self) -> &str {
        &self.resource
    }

    pub fn interval(&self) -> Range {
        self.interval
    }
}

impl fmt::Display for ConflictError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{} is taken during {}", self.resource, self.interval)
    }
}

impl Error for ConflictError {}
