use std::panic::{AssertUnwindSafe, catch_unwind};

use kestrel_numeric::{Rational, approximation, rationals};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn keeps_lowest_terms_and_a_positive_denominator() {
    assert_eq!(Rational::new(1, 2), Rational::new(2, 4));
    assert_eq!(Rational::new(-1, 2), Rational::new(3, -6));
    assert_eq!(1, Rational::new(0, -5).denominator());
    assert!(panics(|| Rational::new(1, 0)));
}

#[test]
fn parses_fractions_whole_numbers_and_decimals() {
    assert_eq!(Ok(Rational::of(3, 4)), Rational::parse("3/4"));
    assert_eq!(Ok(Rational::of(3, 4)), Rational::parse(" 0.75 "));
    assert_eq!(Ok(Rational::of(-11, 4)), Rational::parse("-2.75"));
    assert_eq!(Ok(Rational::of(-1, 2)), Rational::parse("-.5"));
    assert_eq!(Ok(Rational::whole(42)), Rational::parse("42"));
    assert!(Rational::parse("1.2.3").is_err());
    assert!(Rational::parse("").is_err());
}

#[test]
fn arithmetic_agrees_with_its_inverse() {
    for a in -40..=40_i64 {
        for b in 1..=25_i64 {
            let left = Rational::of(a, b);
            for c in 1..=12_i64 {
                let right = Rational::of(c * 7 - 40, c);
                assert_eq!(left, left.plus(right).minus(right));
                if right.signum() != 0 {
                    assert_eq!(left, left.times(right).divided_by(right));
                }
                assert_eq!(left.plus(right), right.plus(left));
                assert_eq!((a * c - (c * 7 - 40) * b).signum(), left.cmp(&right) as i64);
            }
        }
    }
}

#[test]
fn writes_decimals_rounding_half_away_from_zero() {
    assert_eq!("0.33", Rational::of(1, 3).to_decimal(2));
    assert_eq!("0.67", Rational::of(2, 3).to_decimal(2));
    assert_eq!("-0.125", Rational::of(-1, 8).to_decimal(3));
    assert_eq!("-0.13", Rational::of(-1, 8).to_decimal(2));
    assert_eq!("3", Rational::of(5, 2).to_decimal(0));
    assert_eq!("0.00", Rational::of(1, 1000).to_decimal(2));
    assert_eq!("0.00", Rational::of(-1, 1000).to_decimal(2));
    assert_eq!("12.500", Rational::of(25, 2).to_decimal(3));
}

#[test]
fn decimals_parse_back_to_the_same_value() {
    for n in (-5000..=5000_i64).step_by(7) {
        let value = Rational::of(n, 1000);
        assert_eq!(Ok(value), Rational::parse(&value.to_decimal(3)));
    }
}

#[test]
fn floors_towards_negative_infinity() {
    assert_eq!(2, Rational::of(5, 2).floor());
    assert_eq!(-3, Rational::of(-5, 2).floor());
    assert_eq!(-2, Rational::of(-4, 2).floor());
}

#[test]
fn approximates_within_the_denominator_bound() {
    assert_eq!(Rational::of(22, 7), approximation::of(std::f64::consts::PI, 10));
    assert_eq!(Rational::of(355, 113), approximation::of(std::f64::consts::PI, 1000));
    assert_eq!(Rational::of(-1, 3), approximation::of(-1.0 / 3.0, 100));
    for i in 1..3000 {
        let value = f64::from(i).sqrt() / 3.0;
        let fraction = approximation::of(value, 10_000);
        assert!(fraction.denominator() <= 10_000);
        assert!(approximation::error(fraction, value) < 1e-4, "Too far from {value}: {fraction}");
    }
}

#[test]
fn shares_a_total_exactly() {
    let mut weights = Vec::new();
    for i in 1..=30 {
        weights.push(Rational::of(i, 7));
    }
    let parts = rationals::share(Rational::whole(1000), &weights);
    assert_eq!(Rational::whole(1000), rationals::sum(&parts));
    assert_eq!(rationals::max(&parts), Some(parts[29]));
    assert_eq!(rationals::min(&parts), Some(parts[0]));
    assert_eq!(Some(Rational::of(100, 3)), rationals::mean(&parts));
}
