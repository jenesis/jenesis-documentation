use std::collections::HashSet;
use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Name@@Hasher, @@name@@_fingerprint, @@name@@_hash};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

/// Each row: a text and the fingerprint of its hash.
const VECTORS: &[[&str; 2]] = &[
@@VECTOR_ROWS@@
];

#[test]
fn hashes_the_known_vectors() {
    for vector in VECTORS {
        assert_eq!(vector[1], @@name@@_fingerprint::of(vector[0]), "{}", vector[0]);
        assert_eq!(Ok(@@name@@_hash::hash(vector[0])), @@name@@_fingerprint::parse(vector[1]));
    }
}

#[test]
fn pieces_give_the_hash_of_the_whole() {
    let bytes = "The quick brown fox jumps over the lazy dog".as_bytes();
    let mut hasher = @@Name@@Hasher::new();
    for &value in bytes {
        hasher.update_byte(value);
    }
    assert_eq!(@@name@@_hash::hash(bytes), hasher.value());
    assert_eq!(@@name@@_hash::hash(bytes), @@Name@@Hasher::new().update(bytes).value());
}

#[test]
fn distinct_keys_rarely_collide() {
    let mut hashes = HashSet::new();
    for key in 0..20000 {
        hashes.insert(@@name@@_hash::hash(format!("key-{key}")));
    }
    assert_eq!(@@DISTINCT@@, hashes.len());
}

#[test]
fn spreads_keys_over_buckets() {
    let mut counts = [0; 61];
    for key in 0..20000 {
        counts[@@name@@_hash::bucket(@@name@@_hash::hash(format!("user/{key}/profile")), 61)] += 1;
    }
    let mut least = i32::MAX;
    let mut most = 0;
    for count in counts {
        least = least.min(count);
        most = most.max(count);
    }
    assert_eq!(@@LEAST@@, least);
    assert_eq!(@@MOST@@, most);
    assert!(panics(|| @@name@@_hash::bucket(1, 0)));
}

#[test]
fn fingerprints_read_back() {
    let mask = if @@name@@_hash::BITS == 64 { u64::MAX } else { (1 << @@name@@_hash::BITS) - 1 };
    let mut value: u64 = 1;
    for round in 0..2000 {
        value = value.wrapping_mul(6364136223846793005).wrapping_add(round) & mask;
        assert_eq!(Ok(value), @@name@@_fingerprint::parse(&@@name@@_fingerprint::format(value)));
    }
    assert_eq!(@@name@@_fingerprint::LENGTH, @@name@@_fingerprint::of("").len());
    assert!(@@name@@_fingerprint::of("a").chars().all(|digit| digit.is_ascii_hexdigit()));
    assert!(@@name@@_fingerprint::parse("12").is_err());
    assert!(@@name@@_fingerprint::parse(&"g".repeat(@@name@@_fingerprint::LENGTH)).is_err());
}
