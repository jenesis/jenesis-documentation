use std::error::Error;

use kestrel_numeric::Rational;

/// Turns a text into a value, and answers with an error for a text it cannot read.
pub type Converter = Box<dyn Fn(&str) -> Result<Value, Box<dyn Error + Send + Sync>> + Send + Sync>;

/// An amount of a quantity in its base unit, as the converter of the name given read it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Quantity {
    name: &'static str,
    amount: Rational,
}

impl Quantity {
    pub fn new(name: &'static str, amount: Rational) -> Quantity {
        Quantity { name, amount }
    }

    /// The name of the converter that read the quantity.
    pub fn name(&self) -> &'static str {
        self.name
    }

    /// The amount in the base unit of the quantity.
    pub fn amount(&self) -> Rational {
        self.amount
    }
}

/// What a converter yields.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Value {
    Long(i64),
    Int(i32),
    Bool(bool),
    Rational(Rational),
    Bytes(Vec<u8>),
    Text(String),
    Quantity(Quantity),
}

impl Value {
    /// The name of the kind of value this is.
    pub fn kind(&self) -> &'static str {
        match self {
            Value::Long(_) => "Long",
            Value::Int(_) => "Int",
            Value::Bool(_) => "Bool",
            Value::Rational(_) => "Rational",
            Value::Bytes(_) => "Bytes",
            Value::Text(_) => "Text",
            Value::Quantity(_) => "Quantity",
        }
    }
}

/// A type that one kind of value holds.
pub trait FromValue: Sized {
    /// The name of the kind of value that holds the type.
    const KIND: &'static str;

    /// What the value holds, or nothing where it is of another kind.
    fn from_value(value: Value) -> Option<Self>;
}

macro_rules! kind {
    ($type:ty, $kind:ident) => {
        impl From<$type> for Value {
            fn from(value: $type) -> Value {
                Value::$kind(value)
            }
        }

        impl FromValue for $type {
            const KIND: &'static str = stringify!($kind);

            fn from_value(value: Value) -> Option<$type> {
                match value {
                    Value::$kind(value) => Some(value),
                    _ => None,
                }
            }
        }
    };
}

kind!(i64, Long);
kind!(i32, Int);
kind!(bool, Bool);
kind!(Rational, Rational);
kind!(Vec<u8>, Bytes);
kind!(String, Text);
kind!(Quantity, Quantity);
