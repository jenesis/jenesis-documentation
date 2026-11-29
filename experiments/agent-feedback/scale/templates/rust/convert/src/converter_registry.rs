use std::collections::BTreeMap;
use std::error::Error;

use super::{ConversionError, Converter, FromValue, Value};

/// Converters by name.
#[derive(Default)]
pub struct ConverterRegistry {
    converters: BTreeMap<String, Converter>,
}

impl ConverterRegistry {
    pub fn new() -> ConverterRegistry {
        ConverterRegistry::default()
    }

    /// Adds a converter. Panics for a blank name and for a name that is registered already.
    pub fn register<T, E>(
        &mut self,
        name: &str,
        converter: impl Fn(&str) -> Result<T, E> + Send + Sync + 'static,
    ) -> &mut ConverterRegistry
    where
        T: Into<Value>,
        E: Into<Box<dyn Error + Send + Sync>>,
    {
        if name.trim().is_empty() {
            panic!("A converter needs a name");
        }
        if self.converters.contains_key(name) {
            panic!("A converter named {name} is registered already");
        }
        let converter: Converter = Box::new(move |text: &str| converter(text).map(Into::into).map_err(Into::into));
        self.converters.insert(name.to_string(), converter);
        self
    }

    pub fn supports(&self, name: &str) -> bool {
        self.converters.contains_key(name)
    }

    /// The names of the converters, in ascending order.
    pub fn names(&self) -> Vec<&str> {
        self.converters.keys().map(String::as_str).collect()
    }

    pub fn convert(&self, name: &str, text: &str) -> Result<Value, ConversionError> {
        let Some(converter) = self.converters.get(name) else {
            return Err(ConversionError::new(name, "no such converter", None));
        };
        converter(text).map_err(|error| match error.downcast::<ConversionError>() {
            Ok(conversion) => *conversion,
            Err(error) => ConversionError::new(name, format!("cannot read '{text}'"), Some(error)),
        })
    }

    /// Converts the text and answers with an error where the converter yields another kind of value than `T`.
    pub fn convert_as<T: FromValue>(&self, name: &str, text: &str) -> Result<T, ConversionError> {
        let value = self.convert(name, text)?;
        let kind = value.kind();
        T::from_value(value)
            .ok_or_else(|| ConversionError::new(name, format!("yields a {kind}, not a {}", T::KIND), None))
    }
}
