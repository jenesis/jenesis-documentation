use std::error::Error;
use std::fmt;

/// Tells that no run of free @@things@@ is long enough for a request.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct @@Kind@@ExhaustedError {
    requested: i64,
    available: i64,
}

impl @@Kind@@ExhaustedError {
    pub fn new(requested: i64, available: i64) -> @@Kind@@ExhaustedError {
        @@Kind@@ExhaustedError { requested, available }
    }

    pub fn requested(&self) -> i64 {
        self.requested
    }
}

impl fmt::Display for @@Kind@@ExhaustedError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "No {} consecutive @@things@@ are free; {} are free in all", self.requested, self.available)
    }
}

impl Error for @@Kind@@ExhaustedError {}
