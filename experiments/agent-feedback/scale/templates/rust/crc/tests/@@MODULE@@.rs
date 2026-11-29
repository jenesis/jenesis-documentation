use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Name@@, @@name@@_trailer};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn noise(length: usize, seed: u64) -> Vec<u8> {
    let mut bytes = vec![0; length];
    let mut state = seed;
    for byte in bytes.iter_mut() {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        *byte = (state >> 56) as u8;
    }
    bytes
}

#[test]
fn matches_the_published_check_values() {
    assert_eq!(@@CHECK@@, @@Name@@::of(b"123456789"));
    assert_eq!(@@CHECK_EMPTY@@, @@Name@@::of(&[]));
    assert_eq!(@@CHECK_TEXT@@, @@Name@@::of(b"The quick brown fox jumps over the lazy dog"));
}

#[test]
fn pieces_give_the_checksum_of_the_whole() {
    let bytes = noise(4096, @@SEED@@);
    let whole = @@Name@@::of(&bytes);
    for cut in (0..=bytes.len()).step_by(97) {
        let mut checksum = @@Name@@::new();
        checksum.update(&bytes[..cut]);
        for &byte in &bytes[cut..] {
            checksum.update_byte(byte);
        }
        assert_eq!(whole, checksum.value());
        assert_eq!(whole, checksum.reset().update(&bytes).value());
    }
    assert_eq!(@@Name@@::of(&bytes[10..30]), @@Name@@::of(&bytes[10..30].to_vec()));
    assert!(panics(|| @@Name@@::of(&bytes[4090..4100])));
}

#[test]
fn the_trailer_detects_every_flipped_bit() {
    for round in 0..60 {
        let mut framed = @@name@@_trailer::append(&noise(1 + round * 3, round as u64));
        assert!(@@name@@_trailer::verify(&framed));
        for bit in 0..framed.len() * 8 {
            framed[bit / 8] ^= 1 << (bit % 8);
            assert!(!@@name@@_trailer::verify(&framed), "bit {bit}");
            framed[bit / 8] ^= 1 << (bit % 8);
        }
    }
}

#[test]
fn strips_the_trailer() {
    let message = b"kestrel";
    let mut framed = @@name@@_trailer::append(message);
    assert_eq!(message.len() + @@Name@@::WIDTH as usize / 8, framed.len());
    assert_eq!(Some(message.to_vec()), @@name@@_trailer::strip(&framed));
    framed[0] = framed[0].wrapping_add(1);
    assert_eq!(None, @@name@@_trailer::strip(&framed));
    assert!(!@@name@@_trailer::verify(&[]));
}
