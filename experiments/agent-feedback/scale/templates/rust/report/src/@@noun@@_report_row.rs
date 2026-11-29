use kestrel_units_duration::Duration;

/// One line of a report: a @@noun@@, the time it was reserved, in how many reservations, and the share of the
/// window.
#[derive(Debug, Clone, PartialEq)]
pub struct @@Noun@@ReportRow {
    name: String,
    reserved: Duration,
    reservations: usize,
    utilisation: f64,
}

impl @@Noun@@ReportRow {
    pub fn new(name: impl Into<String>, reserved: Duration, reservations: usize, utilisation: f64) -> @@Noun@@ReportRow {
        @@Noun@@ReportRow { name: name.into(), reserved, reservations, utilisation }
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn reserved(&self) -> Duration {
        self.reserved
    }

    pub fn reservations(&self) -> usize {
        self.reservations
    }

    pub fn utilisation(&self) -> f64 {
        self.utilisation
    }
}
