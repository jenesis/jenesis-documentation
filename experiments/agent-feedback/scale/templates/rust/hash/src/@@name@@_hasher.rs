const BASIS: u64 = @@BASIS@@;
const PRIME: u64 = @@PRIME@@;
const MASK: u64 = @@MASK@@;

/// Computes the @@TITLE@@ hash of bytes piece by piece.
#[derive(Debug, Clone)]
pub struct @@Name@@Hasher {
    hash: u64,
}

impl @@Name@@Hasher {
    pub fn new() -> @@Name@@Hasher {
        @@Name@@Hasher { hash: BASIS }
    }

    pub fn update_byte(&mut self, value: u8) -> &mut @@Name@@Hasher {
        let hash = @@STEP@@;
        self.hash = hash & MASK;
        self
    }

    pub fn update(&mut self, bytes: &[u8]) -> &mut @@Name@@Hasher {
        for &value in bytes {
            self.update_byte(value);
        }
        self
    }

    /// The hash of the bytes given so far, in the lowest @@BITS@@ bits.
    pub fn value(&self) -> u64 {
        self.hash
    }
}

impl Default for @@Name@@Hasher {
    fn default() -> @@Name@@Hasher {
        @@Name@@Hasher::new()
    }
}
