//! The converters every registry starts with, and the registry of all converters this library ships.

use std::sync::LazyLock;

use kestrel_numeric::Rational;

use super::standard_converters;
use super::{ConversionError, ConverterRegistry};

static STANDARD: LazyLock<ConverterRegistry> = LazyLock::new(build);

/// The registry of the built-in converters and of those the other modules contribute.
pub fn standard() -> &'static ConverterRegistry {
    &STANDARD
}

/// Reads a whole number; digits may be grouped with underscores, as in `1_000_000`.
pub fn to_long(text: &str) -> Result<i64, ConversionError> {
    let trimmed = text.trim();
    if trimmed.starts_with('_') || trimmed.ends_with('_') || trimmed.contains("__") {
        return Err(ConversionError::new("long", format!("Misplaced underscore in: {text}"), None));
    }
    trimmed
        .replace('_', "")
        .parse()
        .map_err(|error| ConversionError::new("long", format!("cannot read '{text}'"), Some(Box::new(error))))
}

pub fn to_int(text: &str) -> Result<i32, ConversionError> {
    i32::try_from(to_long(text)?)
        .map_err(|error| ConversionError::new("int", format!("cannot read '{text}'"), Some(Box::new(error))))
}

pub fn to_boolean(text: &str) -> Result<bool, ConversionError> {
    match text.trim().to_lowercase().as_str() {
        "true" | "yes" | "on" | "1" => Ok(true),
        "false" | "no" | "off" | "0" => Ok(false),
        _ => Err(ConversionError::new("boolean", format!("Neither true nor false: {text}"), None)),
    }
}

fn build() -> ConverterRegistry {
    let mut registry = ConverterRegistry::new();
    registry.register("long", to_long);
    registry.register("int", to_int);
    registry.register("boolean", to_boolean);
    registry.register("rational", Rational::parse);
    standard_converters::register_all(&mut registry);
    registry
}
