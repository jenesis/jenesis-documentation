use std::error::Error;
use std::fmt;

/// Tells why a text is no @@TITLE@@ encoding.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct @@Name@@Error {
    message: String,
    position: usize,
}

impl @@Name@@Error {
    pub fn new(message: impl Into<String>, position: usize) -> @@Name@@Error {
        @@Name@@Error { message: format!("{} at position {position}", message.into()), position }
    }

    /// The index of the character that could not be read.
    pub fn position(&self) -> usize {
        self.position
    }
}

impl fmt::Display for @@Name@@Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for @@Name@@Error {}
