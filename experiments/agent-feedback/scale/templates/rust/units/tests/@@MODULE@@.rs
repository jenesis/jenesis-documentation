use kestrel_numeric::Rational;
use @@CRATE@@::{@@Q@@, @@Q@@Unit, @@q@@s};

/// Each row: from, to, and how many of the second unit one of the first is.
const FACTORS: &[[&str; 3]] = &[
@@FACTOR_ROWS@@
];

#[test]
fn converts_between_every_pair_of_units() {
    assert_eq!(@@Q@@Unit::values().len() * @@Q@@Unit::values().len(), FACTORS.len());
    for row in FACTORS {
        let from = @@Q@@Unit::of_symbol(row[0]).unwrap();
        let to = @@Q@@Unit::of_symbol(row[1]).unwrap();
        assert_eq!(Rational::parse(row[2]).unwrap(), @@Q@@::of(1, from).in_unit(to), "{} in {}", row[0], row[1]);
        assert_eq!(Rational::parse(row[2]).unwrap(), @@q@@s::factor(from, to));
    }
}

#[test]
fn parses_an_amount_with_its_unit() {
    assert_eq!(
        Ok(@@Q@@::of(Rational::parse("12.5").unwrap(), @@Q@@Unit::@@FIRSTVARIANT@@)),
        @@Q@@::parse("12.5 @@FIRSTSYMBOL@@")
    );
    assert_eq!(Ok(@@Q@@::of(3, @@Q@@Unit::@@LASTVARIANT@@)), @@Q@@::parse(" 3@@LASTSYMBOL@@ "));
    assert_eq!(Ok(@@Q@@::of(7, @@Q@@Unit::base())), @@Q@@::parse("7"));
    assert!(@@Q@@::parse("7 parsecs").is_err());
    assert!(@@Q@@::parse("@@FIRSTSYMBOL@@").is_err());
}

#[test]
fn formats_and_parses_back() {
    for &unit in @@Q@@Unit::values() {
        for thousandths in (1..4000_i64).step_by(13) {
            let value = @@Q@@::of(Rational::of(thousandths, 1000), unit);
            assert_eq!(Ok(value), @@Q@@::parse(&value.format(unit, 3)));
        }
    }
}

#[test]
fn adds_and_compares_across_units() {
    let small = @@Q@@::of(1, @@Q@@Unit::@@SMALLVARIANT@@);
    let large = @@Q@@::of(1, @@Q@@Unit::@@LARGEVARIANT@@);
    assert!(small < large);
    assert_eq!(large, large.plus(small).minus(small));
    assert_eq!(large.plus(large), large.times(Rational::whole(2)));
    assert_eq!(large.plus(small), @@q@@s::sum(&[small, large]));
}

#[test]
fn picks_the_largest_unit_that_fits() {
    assert_eq!(@@Q@@Unit::@@LARGEVARIANT@@, @@Q@@::of(1, @@Q@@Unit::@@LARGEVARIANT@@).best_unit());
    assert_eq!(@@Q@@Unit::@@LARGEVARIANT@@, @@Q@@::of(5, @@Q@@Unit::@@LARGEVARIANT@@).best_unit());
    assert_eq!(
        @@Q@@Unit::@@SMALLVARIANT@@,
        @@Q@@::of(Rational::of(1, 1000), @@Q@@Unit::@@SMALLVARIANT@@).best_unit()
    );
}

#[test]
fn reads_lists_and_writes_ladders() {
    let values = @@q@@s::parse_all("1 @@FIRSTSYMBOL@@, 2 @@LASTSYMBOL@@,, 3").unwrap();
    assert_eq!(3, values.len());
    assert_eq!(@@Q@@::of(2, @@Q@@Unit::@@LASTVARIANT@@), values[1]);
    let ladder = @@q@@s::ladder(@@Q@@::of(1, @@Q@@Unit::base()), 2);
    assert_eq!(@@Q@@Unit::values().len(), ladder.len());
    assert!(ladder.contains(&"1.00 @@BASESYMBOL@@".to_string()));
}
