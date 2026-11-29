//! Operations over several values of @@quantity@@.

use kestrel_numeric::Rational;

use super::{@@Q@@, @@Q@@ParseError, @@Q@@Unit};

pub fn sum(values: &[@@Q@@]) -> @@Q@@ {
    let mut total = @@Q@@::ZERO;
    for value in values {
        total = total.plus(*value);
    }
    total
}

/// Reads a list such as `@@EXAMPLE@@, @@EXAMPLE@@`; empty entries are skipped.
pub fn parse_all(text: &str) -> Result<Vec<@@Q@@>, @@Q@@ParseError> {
    let mut values = Vec::new();
    for part in text.split(',') {
        if !part.trim().is_empty() {
            values.push(@@Q@@::parse(part)?);
        }
    }
    Ok(values)
}

/// The conversion factor from one unit to another: how many `to` one `from` is.
pub fn factor(from: @@Q@@Unit, to: @@Q@@Unit) -> Rational {
    from.factor().divided_by(to.factor())
}

/// The value in every unit, one line per unit, with the given number of decimals.
pub fn ladder(value: @@Q@@, decimals: u32) -> Vec<String> {
    let mut lines = Vec::new();
    for &unit in @@Q@@Unit::values() {
        lines.push(value.format(unit, decimals));
    }
    lines
}
