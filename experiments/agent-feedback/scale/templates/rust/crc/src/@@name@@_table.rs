//! The parameters of @@TITLE@@ and the table its bytes are folded in with.

pub(super) const WIDTH: u32 = @@WIDTH@@;
const POLYNOMIAL: u64 = @@POLY@@;
pub(super) const INITIAL: u64 = @@INIT@@;
const REFLECT_IN: bool = @@REFIN@@;
const REFLECT_OUT: bool = @@REFOUT@@;
const XOR_OUT: u64 = @@XOROUT@@;
const MASK: u64 = (1 << WIDTH) - 1;

const TABLE: [u64; 256] = table();

const fn table() -> [u64; 256] {
    let top = 1 << (WIDTH - 1);
    let mut table = [0; 256];
    let mut value = 0;
    while value < 256 {
        let mut register = (value as u64) << (WIDTH - 8);
        let mut bit = 0;
        while bit < 8 {
            register = if register & top != 0 { register << 1 ^ POLYNOMIAL } else { register << 1 };
            bit += 1;
        }
        table[value] = register & MASK;
        value += 1;
    }
    table
}

/// Folds one byte into the register.
pub(super) fn step(register: u64, value: u8) -> u64 {
    let input = if REFLECT_IN { reflect(u64::from(value), 8) } else { u64::from(value) };
    (TABLE[((register >> (WIDTH - 8) ^ input) & 0xFF) as usize] ^ register << 8) & MASK
}

/// Turns the register into the checksum.
pub(super) fn finish(register: u64) -> u64 {
    let ordered = if REFLECT_OUT { reflect(register, WIDTH) } else { register };
    (ordered ^ XOR_OUT) & MASK
}

/// The lowest `bits` bits of the value in the opposite order.
fn reflect(value: u64, bits: u32) -> u64 {
    let mut reflected = 0;
    for bit in 0..bits {
        reflected = reflected << 1 | value >> bit & 1;
    }
    reflected
}
