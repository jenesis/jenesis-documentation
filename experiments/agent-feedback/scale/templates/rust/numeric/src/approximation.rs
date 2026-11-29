//! Finds the fraction with a bounded denominator that lies closest to a floating point number.

use super::Rational;

/// Walks the continued fraction of `value` and returns its last convergent whose denominator does not exceed
/// `max_denominator`. Panics for a number that is not finite or too large, and for a bound below one.
pub fn of(value: f64, max_denominator: i64) -> Rational {
    if value.is_nan() || value.is_infinite() {
        panic!("Not a finite number: {value}");
    }
    if max_denominator < 1 {
        panic!("The largest denominator must be positive, not {max_denominator}");
    }
    let negative = value < 0.0;
    let mut rest = value.abs();
    if rest > (i64::MAX / 2) as f64 {
        panic!("Too large to approximate: {value}");
    }
    let (mut previous_numerator, mut previous_denominator) = (1_i64, 0_i64);
    let whole = rest.floor() as i64;
    let (mut numerator, mut denominator) = (whole, 1_i64);
    rest -= whole as f64;
    let mut step = 0;
    while step < 64 && rest > 1e-12 {
        let inverse = 1.0 / rest;
        let term = inverse.floor() as i64;
        let next_denominator = term.wrapping_mul(denominator).wrapping_add(previous_denominator);
        if next_denominator > max_denominator || next_denominator < 0 {
            break;
        }
        let next_numerator = term.wrapping_mul(numerator).wrapping_add(previous_numerator);
        previous_numerator = numerator;
        previous_denominator = denominator;
        numerator = next_numerator;
        denominator = next_denominator;
        rest = inverse - term as f64;
        step += 1;
    }
    Rational::new(if negative { -numerator } else { numerator }, denominator)
}

/// The distance between a fraction and the number it stands for.
pub fn error(fraction: Rational, value: f64) -> f64 {
    (fraction.to_double() - value).abs()
}
