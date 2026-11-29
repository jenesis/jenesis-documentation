use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Name@@BloomFilter, @@name@@_bloom_sizing};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn never_denies_a_key_it_holds() {
    let mut filter = @@Name@@BloomFilter::for_keys(5000, 0.01);
    for key in 0..5000 {
        filter.add(format!("member-{key}"));
    }
    for key in 0..5000 {
        assert!(filter.might_contain(format!("member-{key}")));
    }
    assert_eq!(@@SET_BITS@@, filter.set_bits());
    assert_eq!(@@ADDED@@, filter.added());
}

#[test]
fn rarely_takes_a_stranger_for_a_member() {
    let mut filter = @@Name@@BloomFilter::for_keys(5000, 0.01);
    for key in 0..5000 {
        filter.add(format!("member-{key}"));
    }
    let mut mistaken = 0;
    for key in 0..20000 {
        mistaken += if filter.might_contain(format!("stranger-{key}")) { 1 } else { 0 };
    }
    assert_eq!(@@MISTAKEN@@, mistaken);
}

#[test]
fn sizes_itself_for_the_keys() {
    assert_eq!(47926, @@name@@_bloom_sizing::bits(5000, 0.01));
    assert_eq!(7, @@name@@_bloom_sizing::hashes(5000, 47926));
    assert!((0.01 - @@name@@_bloom_sizing::false_positives(5000, 47926, 7)).abs() <= 0.0005);
    let filter = @@Name@@BloomFilter::for_keys(5000, 0.01);
    assert_eq!(47926, filter.bits());
    assert_eq!(7, filter.hashes());
    assert!(panics(|| @@name@@_bloom_sizing::bits(0, 0.01)));
    assert!(panics(|| @@name@@_bloom_sizing::bits(10, 1.0)));
    assert!(panics(|| @@Name@@BloomFilter::new(64, 0)));
    assert!(panics(|| @@Name@@BloomFilter::new(0, 1)));
}

#[test]
fn adding_twice_changes_nothing() {
    let mut filter = @@Name@@BloomFilter::new(4096, 3);
    assert!(filter.add("kestrel"));
    assert!(!filter.add("kestrel"));
    assert_eq!(1, filter.added());
    assert!(filter.set_bits() <= 3);
}

#[test]
fn merges_filters_of_one_shape() {
    let mut first = @@Name@@BloomFilter::new(8192, 4);
    let mut second = @@Name@@BloomFilter::new(8192, 4);
    for key in 0..300 {
        (if key % 2 == 0 { &mut first } else { &mut second }).add(format!("key-{key}"));
    }
    first.merge(&second);
    for key in 0..300 {
        assert!(first.might_contain(format!("key-{key}")));
    }
    assert!(panics(|| first.merge(&@@Name@@BloomFilter::new(8192, 5))));
}
