//! Writes a @@TITLE@@ hash as hexadecimal digits and reads it back.

use std::error::Error;
use std::fmt;

use super::@@name@@_hash;

/// The number of digits a hash is written with.
pub const LENGTH: usize = @@name@@_hash::BITS as usize / 4;

const DIGITS: &[u8] = b"0123456789abcdef";

/// Tells why a text is no fingerprint.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct @@Name@@FingerprintError {
    message: String,
}

impl fmt::Display for @@Name@@FingerprintError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for @@Name@@FingerprintError {}

pub fn of(text: &str) -> String {
    format(@@name@@_hash::hash(text))
}

pub fn format(hash: u64) -> String {
    let mut digits = String::with_capacity(LENGTH);
    for i in 0..LENGTH {
        digits.push(DIGITS[(hash >> (4 * (LENGTH - 1 - i)) & 0xF) as usize] as char);
    }
    digits
}

pub fn parse(fingerprint: &str) -> Result<u64, @@Name@@FingerprintError> {
    let length = fingerprint.chars().count();
    if length != LENGTH {
        return Err(@@Name@@FingerprintError { message: format!("A fingerprint has {LENGTH} digits, not {length}") });
    }
    let mut hash = 0;
    for character in fingerprint.chars() {
        let lower = character.to_ascii_lowercase();
        let Some(digit) = DIGITS.iter().position(|&digit| digit as char == lower) else {
            return Err(@@Name@@FingerprintError { message: format!("Not a hexadecimal digit: {character}") });
        };
        hash = hash << 4 | digit as u64;
    }
    Ok(hash)
}
