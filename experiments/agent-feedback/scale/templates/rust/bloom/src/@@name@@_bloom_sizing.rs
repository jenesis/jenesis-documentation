//! The arithmetic of a Bloom filter: how large to make one, and how often it errs.

/// The number of bits at which a filter of `keys` keys answers wrongly with the given probability. Panics for no
/// keys and for a probability that is not between 0 and 1.
pub fn bits(keys: usize, false_positives: f64) -> usize {
    if keys < 1 || !(false_positives > 0.0 && false_positives < 1.0) {
        panic!("A filter is sized for at least one key and a probability between 0 and 1");
    }
    let bits = -(keys as f64) * false_positives.ln() / (2_f64.ln() * 2_f64.ln());
    f64::from(i32::MAX - 64).min(bits.ceil()) as usize
}

/// The number of hashes that errs least for a filter of `bits` bits holding `keys` keys.
pub fn hashes(keys: usize, bits: usize) -> u32 {
    1.max((bits as f64 / keys as f64 * 2_f64.ln()).round() as u32)
}

/// The probability that a filter answers yes for a key it does not hold.
pub fn false_positives(keys: usize, bits: usize, hashes: u32) -> f64 {
    (1.0 - (-f64::from(hashes) * keys as f64 / bits as f64).exp()).powi(hashes as i32)
}
