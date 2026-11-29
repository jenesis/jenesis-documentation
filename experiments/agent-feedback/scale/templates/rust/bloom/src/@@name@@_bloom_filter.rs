use @@HASH_CRATE@@::@@Name@@Hasher;

use super::@@name@@_bloom_bits::@@Name@@BloomBits;
use super::@@name@@_bloom_sizing;

/// A Bloom filter over the @@TITLE@@ hash: it never denies a key it holds, and takes a key it does not hold for
/// one it holds with a small probability. The positions of a key are derived from two hashes of it.
#[derive(Debug, Clone)]
pub struct @@Name@@BloomFilter {
    bits: @@Name@@BloomBits,
    hashes: u32,
    added: usize,
}

impl @@Name@@BloomFilter {
    /// A filter of a number of bits and of hashes. Panics where either is zero.
    pub fn new(bits: usize, hashes: u32) -> @@Name@@BloomFilter {
        if hashes < 1 {
            panic!("A filter needs at least one hash, not {hashes}");
        }
        @@Name@@BloomFilter { bits: @@Name@@BloomBits::new(bits), hashes, added: 0 }
    }

    /// A filter sized for a number of keys and a probability of answering wrongly.
    pub fn for_keys(keys: usize, false_positives: f64) -> @@Name@@BloomFilter {
        let bits = @@name@@_bloom_sizing::bits(keys, false_positives);
        @@Name@@BloomFilter::new(bits, @@name@@_bloom_sizing::hashes(keys, bits))
    }

    /// Adds a key, bytes or a text, and answers whether the filter changed, which it does not for a key it holds.
    pub fn add(&mut self, key: impl AsRef<[u8]>) -> bool {
        let key = key.as_ref();
        let first = @@Name@@Hasher::new().update(key).value();
        let second = @@Name@@Hasher::new().update(key).update_byte(0x5F).value() | 1;
        let mut changed = false;
        for i in 0..u64::from(self.hashes) {
            changed |= self.bits.set((first.wrapping_add(i.wrapping_mul(second)) % self.bits.size() as u64) as usize);
        }
        self.added += if changed { 1 } else { 0 };
        changed
    }

    pub fn might_contain(&self, key: impl AsRef<[u8]>) -> bool {
        let key = key.as_ref();
        let first = @@Name@@Hasher::new().update(key).value();
        let second = @@Name@@Hasher::new().update(key).update_byte(0x5F).value() | 1;
        for i in 0..u64::from(self.hashes) {
            if !self.bits.get((first.wrapping_add(i.wrapping_mul(second)) % self.bits.size() as u64) as usize) {
                return false;
            }
        }
        true
    }

    /// Adds every key of another filter of the same size and number of hashes. Panics for a filter of another
    /// shape.
    pub fn merge(&mut self, other: &@@Name@@BloomFilter) {
        if other.bits.size() != self.bits.size() || other.hashes != self.hashes {
            panic!("Only filters of one size and number of hashes can be merged");
        }
        self.bits.or(&other.bits);
        self.added += other.added;
    }

    pub fn bits(&self) -> usize {
        self.bits.size()
    }

    pub fn hashes(&self) -> u32 {
        self.hashes
    }

    /// The number of bits that are set.
    pub fn set_bits(&self) -> usize {
        self.bits.cardinality()
    }

    /// The number of additions that changed the filter.
    pub fn added(&self) -> usize {
        self.added
    }
}
