use std::panic::{AssertUnwindSafe, catch_unwind};

use @@RANDOM_CRATE@@::@@Name@@Random;
use @@CRATE@@::{@@Name@@Histogram, @@Name@@Reservoir, @@Name@@WeightedChoice};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn point_mass() -> @@Name@@Histogram {
    let mut histogram = @@Name@@Histogram::new(2);
    histogram.record(0);
    histogram
}

#[test]
fn keeps_everything_until_the_sample_is_full() {
    let mut random = @@Name@@Random::new(1);
    let mut reservoir = @@Name@@Reservoir::new(5, &mut random);
    reservoir.offer(10);
    reservoir.offer(20);
    assert_eq!(vec![10, 20], reservoir.sample());
    assert_eq!(2, reservoir.seen());
    assert!(panics(|| {
        @@Name@@Reservoir::new(0, &mut @@Name@@Random::new(1));
    }));
}

#[test]
fn draws_the_known_sample() {
    let mut random = @@Name@@Random::new(@@SEED@@);
    let mut reservoir = @@Name@@Reservoir::new(8, &mut random);
    for value in 0..1000 {
        reservoir.offer(value * value);
    }
    assert_eq!(vec![@@RESERVOIR@@], reservoir.sample());
}

#[test]
fn samples_every_value_about_as_often() {
    let mut random = @@Name@@Random::new(77);
    let mut histogram = @@Name@@Histogram::new(50);
    for _round in 0..3000 {
        let mut reservoir = @@Name@@Reservoir::new(5, &mut random);
        for value in 0..50 {
            reservoir.offer(value);
        }
        for value in reservoir.sample() {
            histogram.record(value as usize);
        }
    }
    assert_eq!(15000, histogram.total());
    let even = [1.0; 50];
    assert!((@@CHI_RESERVOIR@@ - histogram.chi_squared(&even)).abs() <= 1e-9);
    assert!(histogram.chi_squared(&even) < 120.0);
}

#[test]
fn chooses_in_proportion_to_the_weights() {
    let choice = @@Name@@WeightedChoice::new(&[1.0, 0.0, 2.0, 3.0, 4.0]);
    let mut random = @@Name@@Random::new(@@SEED@@);
    let mut histogram = @@Name@@Histogram::new(choice.size());
    for _draw in 0..20000 {
        histogram.record(choice.next(&mut random));
    }
    assert_eq!(0, histogram.count(1));
    assert_eq!(
        [@@WEIGHTED@@],
        [histogram.count(0), histogram.count(2), histogram.count(3), histogram.count(4)]
    );
    assert!((0.4 - histogram.share(4)).abs() <= 0.02);
    assert!(histogram.chi_squared(&[1.0, 0.0, 2.0, 3.0, 4.0]) < 30.0);
}

#[test]
fn refuses_weights_that_cannot_be_chosen_from() {
    assert!(panics(|| @@Name@@WeightedChoice::new(&[])));
    assert!(panics(|| @@Name@@WeightedChoice::new(&[0.0, 0.0])));
    assert!(panics(|| @@Name@@WeightedChoice::new(&[1.0, -1.0])));
    assert!(panics(|| @@Name@@WeightedChoice::new(&[f64::NAN])));
    assert_eq!(f64::INFINITY, point_mass().chi_squared(&[0.0, 1.0]));
    assert!(panics(|| point_mass().chi_squared(&[1.0])));
}
