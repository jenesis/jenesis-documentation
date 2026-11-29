use super::@@name@@_table as table;

/// Computes the @@TITLE@@ checksum of bytes, at once or piece by piece.
#[derive(Debug, Clone)]
pub struct @@Name@@ {
    register: u64,
}

impl @@Name@@ {
    /// The number of bits of a checksum.
    pub const WIDTH: u32 = table::WIDTH;

    pub fn new() -> @@Name@@ {
        @@Name@@ { register: table::INITIAL }
    }

    /// The checksum of the bytes.
    pub fn of(bytes: &[u8]) -> u64 {
        @@Name@@::new().update(bytes).value()
    }

    pub fn update_byte(&mut self, value: u8) -> &mut @@Name@@ {
        self.register = table::step(self.register, value);
        self
    }

    pub fn update(&mut self, bytes: &[u8]) -> &mut @@Name@@ {
        let mut current = self.register;
        for &value in bytes {
            current = table::step(current, value);
        }
        self.register = current;
        self
    }

    /// The checksum of the bytes given so far; more bytes may follow.
    pub fn value(&self) -> u64 {
        table::finish(self.register)
    }

    pub fn reset(&mut self) -> &mut @@Name@@ {
        self.register = table::INITIAL;
        self
    }
}

impl Default for @@Name@@ {
    fn default() -> @@Name@@ {
        @@Name@@::new()
    }
}
