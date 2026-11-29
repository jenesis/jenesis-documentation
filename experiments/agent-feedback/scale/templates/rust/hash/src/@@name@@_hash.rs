//! The @@TITLE@@ hash: @@BITS@@ bits, not for cryptography.

use super::@@Name@@Hasher;

/// The number of bits of a hash.
pub const BITS: u32 = @@BITS@@;

/// The hash of bytes, or of the UTF-8 bytes of a text.
pub fn hash(bytes: impl AsRef<[u8]>) -> u64 {
    @@Name@@Hasher::new().update(bytes.as_ref()).value()
}

/// The bucket, from 0 up to but not including `buckets`, that a hash falls into. Panics where there is no bucket.
pub fn bucket(hash: u64, buckets: usize) -> usize {
    if buckets < 1 {
        panic!("There is at least one bucket, not {buckets}");
    }
    (hash % buckets as u64) as usize
}
