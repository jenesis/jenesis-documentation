use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Name@@Random, @@name@@_jump, @@name@@_shuffle};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn yields_the_known_sequence() {
    let mut random = @@Name@@Random::new(@@SEED@@);
    let expected = [@@FIRST_INTS@@];
    for value in expected {
        assert_eq!(value, random.next(32));
    }
    let mut bounded = @@Name@@Random::new(@@SEED@@);
    let dice = [@@FIRST_DICE@@];
    for value in dice {
        assert_eq!(value, bounded.next_int(6));
    }
}

#[test]
fn stays_within_its_bounds() {
    let mut random = @@Name@@Random::new(7);
    let mut sum: i64 = 0;
    for round in 0..30000 {
        let bound = 1 + round % 1000;
        let value = random.next_int(bound);
        assert!(value >= 0 && value < bound);
        let fraction = random.next_double();
        assert!((0.0..1.0).contains(&fraction));
        sum += i64::from(random.next_int(100));
    }
    assert_eq!(@@SUM@@, sum);
    assert!(panics(|| random.next_int(0)));
    assert!(panics(|| random.next(33)));
}

#[test]
fn jumps_ahead_to_the_same_state() {
    for steps in [0, 1, 2, 3, 64, 1000, 12345] {
        let mut walked = @@Name@@Random::new(99);
        for _step in 0..steps {
            walked.next(@@OUT_BITS@@);
        }
        let mut jumped = @@Name@@Random::new(99);
        @@name@@_jump::skip(&mut jumped, steps);
        assert_eq!(walked.state(), jumped.state(), "{steps} steps");
    }
    let mut origin = @@Name@@Random::new(5);
    let fork = @@name@@_jump::fork(&origin, 1_000_003);
    assert_eq!(5, origin.state());
    assert!(fork.state() != origin.state());
    assert!(panics(|| @@name@@_jump::skip(&mut origin, -1)));
}

#[test]
fn shuffles_into_a_permutation() {
    let mut random = @@Name@@Random::new(2024);
    for size in 0..300 {
        let permutation = @@name@@_shuffle::permutation(size, &mut random);
        let mut seen = vec![false; size];
        for value in permutation {
            assert!(!seen[value as usize]);
            seen[value as usize] = true;
        }
    }
    assert_eq!(vec![@@PERMUTATION@@], @@name@@_shuffle::permutation(10, &mut @@Name@@Random::new(@@SEED@@)));
}

#[test]
fn chooses_distinct_numbers_in_order() {
    let mut random = @@Name@@Random::new(11);
    let mut counts = [0; 20];
    for _round in 0..4000 {
        let chosen = @@name@@_shuffle::choose(20, 5, &mut random);
        assert_eq!(5, chosen.len());
        for i in 0..chosen.len() {
            assert!(i == 0 || chosen[i - 1] < chosen[i]);
            counts[chosen[i] as usize] += 1;
        }
    }
    for count in counts {
        assert!(count > 800 && count < 1200, "One number was chosen {count} times");
    }
    assert_eq!(20, @@name@@_shuffle::choose(20, 20, &mut random).len());
    assert!(panics(|| @@name@@_shuffle::choose(3, 4, &mut random)));
}
