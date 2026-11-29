use kestrel_range::Range;

/// A resource taken for an interval of minutes.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Booking {
    id: i64,
    resource: String,
    interval: Range,
}

impl Booking {
    pub fn new(id: i64, resource: impl Into<String>, interval: Range) -> Booking {
        Booking { id, resource: resource.into(), interval }
    }

    pub fn id(&self) -> i64 {
        self.id
    }

    pub fn resource(&self) -> &str {
        &self.resource
    }

    pub fn interval(&self) -> Range {
        self.interval
    }
}
