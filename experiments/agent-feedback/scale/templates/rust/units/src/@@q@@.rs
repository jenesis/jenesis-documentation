use std::cmp::Ordering;
use std::error::Error;
use std::fmt;

use kestrel_numeric::{NumberFormatError, Rational};

use super::@@Q@@Unit;

/// Tells why a text is no @@quantity@@.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct @@Q@@ParseError {
    message: String,
}

impl @@Q@@ParseError {
    pub fn message(&self) -> &str {
        &self.message
    }
}

impl fmt::Display for @@Q@@ParseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for @@Q@@ParseError {}

impl From<NumberFormatError> for @@Q@@ParseError {
    fn from(error: NumberFormatError) -> @@Q@@ParseError {
        @@Q@@ParseError { message: error.message().to_string() }
    }
}

/// An exact @@quantity@@, held in @@BASESYMBOL@@.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct @@Q@@ {
    amount: Rational,
}

impl @@Q@@ {
    pub const ZERO: @@Q@@ = @@Q@@ { amount: Rational::ZERO };

    /// A @@quantity@@ of an amount in @@BASESYMBOL@@.
    pub fn new(amount: Rational) -> @@Q@@ {
        @@Q@@ { amount }
    }

    /// A @@quantity@@ of an amount, a fraction or a whole number, in a unit.
    pub fn of(amount: impl Into<Rational>, unit: @@Q@@Unit) -> @@Q@@ {
        @@Q@@::new(amount.into().times(unit.factor()))
    }

    /// Reads a number followed by a unit, as in `@@EXAMPLE@@`; a number alone is taken in @@BASESYMBOL@@.
    pub fn parse(text: &str) -> Result<@@Q@@, @@Q@@ParseError> {
        let trimmed = text.trim();
        let mut split = 0;
        while split < trimmed.len() && is_numeric(trimmed.as_bytes()[split], split == 0) {
            split += 1;
        }
        if split == 0 {
            return Err(@@Q@@ParseError { message: format!("No amount in: {text}") });
        }
        let amount = Rational::parse(&trimmed[..split])?;
        let symbol = trimmed[split..].trim();
        let unit = if symbol.is_empty() {
            @@Q@@Unit::base()
        } else {
            @@Q@@Unit::of_symbol(symbol).ok_or_else(|| @@Q@@ParseError {
                message: format!("No unit of @@quantity@@ is written {symbol}"),
            })?
        };
        Ok(@@Q@@::of(amount, unit))
    }

    /// The amount in @@BASESYMBOL@@.
    pub fn amount(&self) -> Rational {
        self.amount
    }

    /// The amount expressed in another unit.
    pub fn in_unit(&self, unit: @@Q@@Unit) -> Rational {
        self.amount.divided_by(unit.factor())
    }

    pub fn plus(&self, other: @@Q@@) -> @@Q@@ {
        @@Q@@::new(self.amount.plus(other.amount))
    }

    pub fn minus(&self, other: @@Q@@) -> @@Q@@ {
        @@Q@@::new(self.amount.minus(other.amount))
    }

    pub fn times(&self, factor: Rational) -> @@Q@@ {
        @@Q@@::new(self.amount.times(factor))
    }

    /// The largest unit in which the amount is at least one, or the smallest unit there is.
    pub fn best_unit(&self) -> @@Q@@Unit {
        let mut best: Option<@@Q@@Unit> = None;
        let mut smallest = @@Q@@Unit::base();
        let size = self.amount.abs();
        for &unit in @@Q@@Unit::values() {
            if unit.factor() < smallest.factor() {
                smallest = unit;
            }
            if unit.factor() <= size && best.is_none_or(|best| unit.factor() > best.factor()) {
                best = Some(unit);
            }
        }
        best.unwrap_or(smallest)
    }

    pub fn format(&self, unit: @@Q@@Unit, decimals: u32) -> String {
        format!("{} {}", self.in_unit(unit).to_decimal(decimals), unit.symbol())
    }
}

fn is_numeric(character: u8, first: bool) -> bool {
    character.is_ascii_digit() || character == b'.' || first && (character == b'-' || character == b'+')
}

impl Ord for @@Q@@ {
    fn cmp(&self, other: &@@Q@@) -> Ordering {
        self.amount.cmp(&other.amount)
    }
}

impl PartialOrd for @@Q@@ {
    fn partial_cmp(&self, other: &@@Q@@) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl fmt::Display for @@Q@@ {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{} {}", self.amount, @@Q@@Unit::base().symbol())
    }
}
