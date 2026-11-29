use std::error::Error;
use std::fmt;

/// Tells that a text cannot be converted, or that no converter of the name asked for is registered.
#[derive(Debug)]
pub struct ConversionError {
    converter: String,
    message: String,
    cause: Option<Box<dyn Error + Send + Sync>>,
}

impl ConversionError {
    pub fn new(
        converter: impl Into<String>,
        message: impl Into<String>,
        cause: Option<Box<dyn Error + Send + Sync>>,
    ) -> ConversionError {
        ConversionError { converter: converter.into(), message: message.into(), cause }
    }

    /// The name of the converter that was asked.
    pub fn converter(&self) -> &str {
        &self.converter
    }
}

impl fmt::Display for ConversionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.converter, self.message)
    }
}

impl Error for ConversionError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        self.cause.as_deref().map(|cause| cause as &(dyn Error + 'static))
    }
}
