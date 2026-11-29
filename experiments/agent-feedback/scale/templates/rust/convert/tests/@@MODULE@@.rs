use std::convert::Infallible;
use std::panic::{AssertUnwindSafe, catch_unwind};

use kestrel_convert::{ConverterRegistry, Value, converters};
use kestrel_numeric::Rational;

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn upper(text: &str) -> Result<String, Infallible> {
    Ok(text.to_uppercase())
}

fn trim(text: &str) -> Result<String, Infallible> {
    Ok(text.trim().to_string())
}

#[test]
fn reads_whole_numbers() {
    assert_eq!(1_000_000, converters::to_long(" 1_000_000 ").unwrap());
    assert_eq!(-42, converters::to_long("-42").unwrap());
    assert_eq!(7, converters::to_int("7").unwrap());
    assert!(converters::to_long("_1").is_err());
    assert!(converters::to_long("1__0").is_err());
    assert!(converters::to_int("3000000000").is_err());
    for value in (-20_000..20_000_i64).step_by(3) {
        assert_eq!(value, converters::to_long(&value.to_string()).unwrap());
    }
}

#[test]
fn reads_booleans() {
    assert!(converters::to_boolean("Yes").unwrap());
    assert!(!converters::to_boolean(" off ").unwrap());
    assert!(converters::to_boolean("maybe").is_err());
}

#[test]
fn the_standard_registry_holds_the_built_ins() {
    let registry = converters::standard();
    assert!(std::ptr::eq(registry, converters::standard()));
    assert_eq!(Value::Long(12), registry.convert("long", "12").unwrap());
    assert_eq!(Rational::of(1, 4), registry.convert_as::<Rational>("rational", "0.25").unwrap());
    assert_eq!(Value::Bool(true), registry.convert("boolean", "on").unwrap());
    assert!(registry.names().contains(&"int"));
}

#[test]
fn names_the_converter_that_failed() {
    let registry = converters::standard();
    let unreadable = registry.convert("long", "x").unwrap_err();
    assert_eq!("long", unreadable.converter());
    assert!(registry.convert("no-such-thing", "1").is_err());
    assert!(registry.convert_as::<String>("long", "1").is_err());
}

#[test]
fn refuses_a_second_converter_of_a_name() {
    let mut registry = ConverterRegistry::new();
    registry.register("upper", upper);
    assert_eq!(Value::Text("ABC".to_string()), registry.convert("upper", "abc").unwrap());
    assert!(registry.supports("upper"));
    assert!(panics(|| {
        registry.register("upper", trim);
    }));
    assert!(panics(|| {
        registry.register(" ", trim);
    }));
}
