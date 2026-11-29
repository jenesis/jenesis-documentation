//! Appends the @@TITLE@@ checksum to a message, the highest byte first, and checks a message that carries one.

use super::@@Name@@;

/// The number of bytes the checksum takes.
pub const LENGTH: usize = @@Name@@::WIDTH as usize / 8;

pub fn append(message: &[u8]) -> Vec<u8> {
    let mut result = message.to_vec();
    result.resize(message.len() + LENGTH, 0);
    write(@@Name@@::of(message), &mut result, message.len());
    result
}

/// Whether the bytes end with the checksum of what precedes it.
pub fn verify(bytes: &[u8]) -> bool {
    if bytes.len() < LENGTH {
        return false;
    }
    let length = bytes.len() - LENGTH;
    @@Name@@::of(&bytes[..length]) == read(bytes, length)
}

/// The message without its checksum, or nothing where the checksum does not match.
pub fn strip(bytes: &[u8]) -> Option<Vec<u8>> {
    if !verify(bytes) {
        return None;
    }
    Some(bytes[..bytes.len() - LENGTH].to_vec())
}

pub fn write(checksum: u64, target: &mut [u8], offset: usize) {
    for i in 0..LENGTH {
        target[offset + i] = (checksum >> (8 * (LENGTH - 1 - i))) as u8;
    }
}

pub fn read(source: &[u8], offset: usize) -> u64 {
    let mut checksum = 0;
    for i in 0..LENGTH {
        checksum = checksum << 8 | u64::from(source[offset + i]);
    }
    checksum
}
