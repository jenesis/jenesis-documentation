//! Moves a @@TITLE@@ generator many steps ahead without computing the numbers in between.

use super::@@Name@@Random;
use super::@@name@@_random::{INCREMENT, MULTIPLIER};

/// Advances the generator by `steps` steps. A step maps the state x to a*x + c; applying that map twice is again
/// such a map, so the map of many steps is found by repeated squaring. Panics for a negative number of steps.
pub fn skip(random: &mut @@Name@@Random, steps: i64) {
    if steps < 0 {
        panic!("A generator cannot step back: {steps}");
    }
    let mut multiplier: u64 = 1;
    let mut increment: u64 = 0;
    let mut step_multiplier = MULTIPLIER;
    let mut step_increment = INCREMENT;
    let mut left = steps;
    while left != 0 {
        if left & 1 != 0 {
            multiplier = multiplier.wrapping_mul(step_multiplier);
            increment = increment.wrapping_mul(step_multiplier).wrapping_add(step_increment);
        }
        step_increment = step_multiplier.wrapping_add(1).wrapping_mul(step_increment);
        step_multiplier = step_multiplier.wrapping_mul(step_multiplier);
        left >>= 1;
    }
    random.set_state(random.state().wrapping_mul(multiplier).wrapping_add(increment));
}

/// A generator that starts where `random` will be after `steps` steps; the original is not moved.
pub fn fork(random: &@@Name@@Random, steps: i64) -> @@Name@@Random {
    let mut fork = @@Name@@Random::new(random.state());
    skip(&mut fork, steps);
    fork
}
