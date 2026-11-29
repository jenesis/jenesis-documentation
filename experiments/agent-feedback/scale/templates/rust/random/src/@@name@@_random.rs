pub(super) const MULTIPLIER: u64 = @@MULTIPLIER@@;
pub(super) const INCREMENT: u64 = @@INCREMENT@@;
const MASK: u64 = @@MASK@@;
const SHIFT: u32 = @@SHIFT@@;
const OUT_BITS: u32 = @@OUT_BITS@@;

/// The @@TITLE@@ linear congruential generator: a state of @@STATE_BITS@@ bits, of which each step yields
/// @@OUT_BITS@@. The same seed gives the same numbers on every platform. Not for cryptography.
#[derive(Debug, Clone)]
pub struct @@Name@@Random {
    state: u64,
}

impl @@Name@@Random {
    pub fn new(seed: u64) -> @@Name@@Random {
        @@Name@@Random { state: seed & MASK }
    }

    /// The state the next number is computed from.
    pub fn state(&self) -> u64 {
        self.state
    }

    pub(super) fn set_state(&mut self, state: u64) {
        self.state = state & MASK;
    }

    /// Moves to the next state and returns the @@OUT_BITS@@ bits it yields.
    fn step(&mut self) -> u64 {
        self.state = self.state.wrapping_mul(MULTIPLIER).wrapping_add(INCREMENT) & MASK;
        self.state >> SHIFT & ((1 << OUT_BITS) - 1)
    }

    /// The next `bits` random bits, from 1 to 32 of them, in the low bits of the result. Panics for another
    /// number of bits.
    pub fn next(&mut self, bits: u32) -> i32 {
        if !(1..=32).contains(&bits) {
            panic!("Between 1 and 32 bits can be drawn, not {bits}");
        }
        let mut drawn: u64 = 0;
        let mut have = 0;
        while have < bits {
            drawn = drawn << OUT_BITS | self.step();
            have += OUT_BITS;
        }
        (drawn >> (have - bits)) as i32
    }

    /// A number from 0 up to, but not including, `bound`, each equally likely. Panics for a bound below one.
    pub fn next_int(&mut self, bound: i32) -> i32 {
        if bound < 1 {
            panic!("The bound must be positive, not {bound}");
        }
        if bound & -bound == bound {
            return (i64::from(bound) * i64::from(self.next(31)) >> 31) as i32;
        }
        let limit = (1_i64 << 31) - (1_i64 << 31) % i64::from(bound);
        loop {
            let drawn = i64::from(self.next(31));
            if drawn < limit {
                return (drawn % i64::from(bound)) as i32;
            }
        }
    }

    /// A number from 0 up to, but not including, 1.
    pub fn next_double(&mut self) -> f64 {
        let high = i64::from(self.next(26)) << 27;
        (high + i64::from(self.next(27))) as f64 * (1.0 / (1_u64 << 53) as f64)
    }

    pub fn next_boolean(&mut self) -> bool {
        self.next(1) != 0
    }
}
