use std::cmp::Ordering;
use std::error::Error;
use std::fmt;

const OVERFLOW: &str = "The fraction leaves the range of a 64-bit number";

/// Tells why a text is no number.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NumberFormatError {
    message: String,
}

impl NumberFormatError {
    pub fn new(message: impl Into<String>) -> NumberFormatError {
        NumberFormatError { message: message.into() }
    }

    pub fn message(&self) -> &str {
        &self.message
    }
}

impl fmt::Display for NumberFormatError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for NumberFormatError {}

/// An exact fraction of two 64-bit numbers, always kept in lowest terms with a positive denominator. Arithmetic
/// that leaves the range of an `i64` panics rather than wrapping around.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct Rational {
    numerator: i64,
    denominator: i64,
}

impl Rational {
    pub const ZERO: Rational = Rational { numerator: 0, denominator: 1 };
    pub const ONE: Rational = Rational { numerator: 1, denominator: 1 };

    /// The fraction in lowest terms. Panics for the denominator zero.
    pub fn new(numerator: i64, denominator: i64) -> Rational {
        if denominator == 0 {
            panic!("A fraction cannot have the denominator zero");
        }
        Rational::reduced(numerator, denominator).expect(OVERFLOW)
    }

    /// A whole number as a fraction.
    pub fn whole(value: i64) -> Rational {
        Rational { numerator: value, denominator: 1 }
    }

    pub fn of(numerator: i64, denominator: i64) -> Rational {
        Rational::new(numerator, denominator)
    }

    /// The fraction of a denominator other than zero, or nothing where it leaves the range of an `i64`.
    fn reduced(mut numerator: i64, mut denominator: i64) -> Option<Rational> {
        if denominator < 0 {
            numerator = numerator.checked_neg()?;
            denominator = denominator.checked_neg()?;
        }
        let divisor = gcd(numerator.wrapping_abs(), denominator);
        if divisor > 1 {
            numerator /= divisor;
            denominator /= divisor;
        }
        Some(Rational { numerator, denominator })
    }

    /// Reads a fraction written as `3/4`, a whole number, or a decimal such as `-2.75`.
    pub fn parse(text: &str) -> Result<Rational, NumberFormatError> {
        let trimmed = text.trim();
        if trimmed.is_empty() {
            return Err(NumberFormatError::new("An empty text is no number"));
        }
        if let Some(slash) = trimmed.find('/') {
            let numerator = parse_long(trimmed[..slash].trim())?;
            let denominator = parse_long(trimmed[slash + 1..].trim())?;
            if denominator == 0 {
                return Err(NumberFormatError::new(format!("The denominator is zero in: {text}")));
            }
            return Rational::reduced(numerator, denominator).ok_or_else(|| too_large(text));
        }
        let Some(point) = trimmed.find('.') else {
            return Ok(Rational::whole(parse_long(trimmed)?));
        };
        let digits = &trimmed[point + 1..];
        if digits.is_empty() || digits.len() > 18 || !digits.bytes().all(|digit| digit.is_ascii_digit()) {
            return Err(NumberFormatError::new(format!("Not a decimal number: {text}")));
        }
        let whole = &trimmed[..point];
        let negative = whole.starts_with('-');
        let mut scale: i64 = 1;
        for _ in 0..digits.len() {
            scale *= 10;
        }
        let integral = if whole.is_empty() || whole == "-" || whole == "+" {
            0
        } else {
            parse_long(whole)?.checked_abs().ok_or_else(|| too_large(text))?
        };
        let numerator = integral
            .checked_mul(scale)
            .and_then(|scaled| scaled.checked_add(parse_long(digits).ok()?))
            .ok_or_else(|| too_large(text))?;
        Ok(Rational::new(if negative { -numerator } else { numerator }, scale))
    }

    pub fn numerator(&self) -> i64 {
        self.numerator
    }

    pub fn denominator(&self) -> i64 {
        self.denominator
    }

    pub fn plus(&self, other: Rational) -> Rational {
        let divisor = gcd(self.denominator, other.denominator);
        let left = self.numerator.checked_mul(other.denominator / divisor).expect(OVERFLOW);
        let right = other.numerator.checked_mul(self.denominator / divisor).expect(OVERFLOW);
        Rational::new(
            left.checked_add(right).expect(OVERFLOW),
            self.denominator.checked_mul(other.denominator / divisor).expect(OVERFLOW),
        )
    }

    pub fn minus(&self, other: Rational) -> Rational {
        self.plus(other.negate())
    }

    pub fn times(&self, other: Rational) -> Rational {
        // Cancelling across the two fractions first keeps the products small.
        let first = gcd(self.numerator.wrapping_abs(), other.denominator);
        let second = gcd(other.numerator.wrapping_abs(), self.denominator);
        Rational::new(
            (self.numerator / first).checked_mul(other.numerator / second).expect(OVERFLOW),
            (self.denominator / second).checked_mul(other.denominator / first).expect(OVERFLOW),
        )
    }

    pub fn divided_by(&self, other: Rational) -> Rational {
        self.times(other.reciprocal())
    }

    pub fn negate(&self) -> Rational {
        Rational::new(self.numerator.checked_neg().expect(OVERFLOW), self.denominator)
    }

    /// One divided by this fraction. Panics for zero.
    pub fn reciprocal(&self) -> Rational {
        if self.numerator == 0 {
            panic!("Zero has no reciprocal");
        }
        Rational::new(self.denominator, self.numerator)
    }

    pub fn abs(&self) -> Rational {
        if self.numerator < 0 { self.negate() } else { *self }
    }

    pub fn signum(&self) -> i32 {
        self.numerator.signum() as i32
    }

    pub fn is_whole(&self) -> bool {
        self.denominator == 1
    }

    /// The largest whole number that is not greater than this fraction.
    pub fn floor(&self) -> i64 {
        self.numerator.div_euclid(self.denominator)
    }

    pub fn to_double(&self) -> f64 {
        self.numerator as f64 / self.denominator as f64
    }

    /// Writes the fraction with exactly `decimals` digits after the point, a half rounded away from zero.
    /// Panics for more than 18 decimals.
    pub fn to_decimal(&self, decimals: u32) -> String {
        if decimals > 18 {
            panic!("Between 0 and 18 decimals can be written, not {decimals}");
        }
        let scale = 10_i128.pow(decimals);
        let scaled = (self.numerator as i128).abs() * scale;
        let divisor = self.denominator as i128;
        let (quotient, remainder) = (scaled / divisor, scaled % divisor);
        let rounded = if remainder << 1 >= divisor { quotient + 1 } else { quotient };
        let mut digits = rounded.to_string();
        let sign = if self.numerator < 0 && rounded != 0 { "-" } else { "" };
        if decimals == 0 {
            return format!("{sign}{digits}");
        }
        let decimals = decimals as usize;
        if digits.len() <= decimals {
            digits = "0".repeat(decimals - digits.len() + 1) + &digits;
        }
        let point = digits.len() - decimals;
        format!("{sign}{}.{}", &digits[..point], &digits[point..])
    }
}

impl From<i64> for Rational {
    fn from(value: i64) -> Rational {
        Rational::whole(value)
    }
}

impl Ord for Rational {
    fn cmp(&self, other: &Rational) -> Ordering {
        let left = self.numerator as i128 * other.denominator as i128;
        let right = other.numerator as i128 * self.denominator as i128;
        left.cmp(&right)
    }
}

impl PartialOrd for Rational {
    fn partial_cmp(&self, other: &Rational) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl fmt::Display for Rational {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.denominator == 1 {
            write!(f, "{}", self.numerator)
        } else {
            write!(f, "{}/{}", self.numerator, self.denominator)
        }
    }
}

fn parse_long(text: &str) -> Result<i64, NumberFormatError> {
    text.parse().map_err(|_| NumberFormatError::new(format!("Not a whole number: {text}")))
}

fn too_large(text: &str) -> NumberFormatError {
    NumberFormatError::new(format!("Too large a number: {text}"))
}

fn gcd(mut a: i64, mut b: i64) -> i64 {
    while b != 0 {
        let remainder = a % b;
        a = b;
        b = remainder;
    }
    if a == 0 { 1 } else { a }
}
