use kestrel_numeric::Rational;

/// The units a @@quantity@@ is written in, each with its size in @@BASESYMBOL@@.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum @@Q@@Unit {
@@UNIT_VARIANTS@@
}

impl @@Q@@Unit {
    const ALL: [@@Q@@Unit; @@UNIT_COUNT@@] = [
@@UNIT_ALL@@
    ];

    /// Every unit, in the order they are declared.
    pub fn values() -> &'static [@@Q@@Unit] {
        &Self::ALL
    }

    pub fn symbol(self) -> &'static str {
        match self {
@@UNIT_SYMBOLS@@
        }
    }

    /// How many @@BASESYMBOL@@ one of this unit is.
    pub fn factor(self) -> Rational {
        match self {
@@UNIT_FACTORS@@
        }
    }

    pub fn base() -> @@Q@@Unit {
        @@Q@@Unit::@@BASEVARIANT@@
    }

    /// The unit written with the symbol, if there is one.
    pub fn of_symbol(symbol: &str) -> Option<@@Q@@Unit> {
        Self::ALL.into_iter().find(|unit| unit.symbol() == symbol)
    }
}
