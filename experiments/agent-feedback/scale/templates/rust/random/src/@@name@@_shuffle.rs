//! Orders and picks with a @@TITLE@@ generator.

use super::@@Name@@Random;

/// Puts the values into a random order, every order equally likely.
pub fn shuffle(values: &mut [i32], random: &mut @@Name@@Random) {
    for i in (1..values.len()).rev() {
        let j = random.next_int(i as i32 + 1) as usize;
        values.swap(i, j);
    }
}

/// The numbers from 0 up to, but not including, `size` in a random order.
pub fn permutation(size: usize, random: &mut @@Name@@Random) -> Vec<i32> {
    let mut values = Vec::with_capacity(size);
    for i in 0..size {
        values.push(i as i32);
    }
    shuffle(&mut values, random);
    values
}

/// `count` different numbers from 0 up to, but not including, `size`, in ascending order. Panics where more are
/// to be chosen than there are.
pub fn choose(size: i32, count: i32, random: &mut @@Name@@Random) -> Vec<i32> {
    if count < 0 || count > size {
        panic!("Cannot choose {count} of {size}");
    }
    let mut chosen = Vec::with_capacity(count as usize);
    let mut value = 0;
    while value < size && (chosen.len() as i32) < count {
        if random.next_int(size - value) < count - chosen.len() as i32 {
            chosen.push(value);
        }
        value += 1;
    }
    chosen
}
