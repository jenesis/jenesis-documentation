//! The converters of the modules this one is built on.

@@CONVERTER_IMPORTS@@

use super::{ConverterRegistry, Quantity};

pub(super) fn register_all(registry: &mut ConverterRegistry) {
@@CONVERTER_LINES@@
}
