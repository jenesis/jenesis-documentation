//! Operations over several fractions at once.

use super::Rational;

pub fn sum(values: &[Rational]) -> Rational {
    let mut total = Rational::ZERO;
    for value in values {
        total = total.plus(*value);
    }
    total
}

/// The mean of the values; no values have none.
pub fn mean(values: &[Rational]) -> Option<Rational> {
    if values.is_empty() {
        return None;
    }
    Some(sum(values).divided_by(Rational::whole(values.len() as i64)))
}

/// The smallest of the values; no values have none.
pub fn min(values: &[Rational]) -> Option<Rational> {
    values.iter().copied().min()
}

/// The largest of the values; no values have none.
pub fn max(values: &[Rational]) -> Option<Rational> {
    values.iter().copied().max()
}

/// Splits `total` into parts proportional to `weights`; the parts add up to the total exactly. Panics where the
/// weights do not add up to more than zero.
pub fn share(total: Rational, weights: &[Rational]) -> Vec<Rational> {
    let weight = sum(weights);
    if weight.signum() <= 0 {
        panic!("The weights must add up to more than zero");
    }
    weights.iter().map(|part| total.times(*part).divided_by(weight)).collect()
}
