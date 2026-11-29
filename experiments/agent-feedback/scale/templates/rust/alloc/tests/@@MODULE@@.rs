use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Kind@@Allocator, @@Kind@@Usage};
use kestrel_range::Range;

const FIRST: i64 = @@Kind@@Allocator::FIRST;
const LIMIT: i64 = @@Kind@@Allocator::LIMIT;
const STEP: i64 = @@Kind@@Allocator::ALIGNMENT;
const ALIGNED: i64 = ceil_div(FIRST, STEP) * STEP;

const fn ceil_div(dividend: i64, divisor: i64) -> i64 {
    -(-dividend).div_euclid(divisor)
}

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

#[test]
fn hands_out_the_lowest_run_first() {
    let mut allocator = @@Kind@@Allocator::new();
    assert_eq!(Ok(Range::of_length(ALIGNED, 3)), allocator.allocate(3));
    let second = allocator.allocate(STEP).unwrap();
    assert_eq!(ceil_div(ALIGNED + 3, STEP) * STEP, second.start());
    assert!(allocator.is_allocated(ALIGNED + 2));
    assert!(!allocator.is_allocated(second.end()));
    assert_eq!(3 + STEP, allocator.used());
    assert_eq!(LIMIT - FIRST - 3 - STEP, allocator.available());
    assert!(panics(|| allocator.allocate(0)));
}

#[test]
fn reuses_what_was_released() {
    let mut allocator = @@Kind@@Allocator::new();
    let first = allocator.allocate(4 * STEP).unwrap();
    let second = allocator.allocate(4 * STEP).unwrap();
    allocator.release(first);
    assert!(!allocator.is_allocated(first.start()));
    assert_eq!(Ok(Range::of_length(first.start(), 2 * STEP)), allocator.allocate(2 * STEP));
    assert_eq!(second.end(), allocator.allocate(3 * STEP).unwrap().start());
    assert_eq!(9 * STEP, allocator.used());
}

#[test]
fn reserves_a_named_run_only_where_it_is_free() {
    let mut allocator = @@Kind@@Allocator::new();
    let run = Range::of_length(ALIGNED + 10 * STEP, 5);
    assert!(allocator.reserve(run));
    assert!(!allocator.reserve(Range::of_length(run.start() + 4, 3)));
    assert!(!allocator.reserve(Range::of(LIMIT - 1, LIMIT + 1)));
    assert_eq!(5, allocator.used());
}

#[test]
fn fails_where_no_run_is_long_enough() {
    let mut allocator = @@Kind@@Allocator::new();
    let exhausted = allocator.allocate(LIMIT - FIRST + 1).unwrap_err();
    assert_eq!(LIMIT - FIRST + 1, exhausted.requested());
    assert_eq!(0, allocator.used());
}

#[test]
fn summarises_its_usage() {
    let mut allocator = @@Kind@@Allocator::new();
    assert_eq!(@@Kind@@Usage::new(0, LIMIT - FIRST, 1, LIMIT - FIRST), allocator.usage());
    assert_eq!(0.0, allocator.usage().fragmentation());
    allocator.reserve(Range::of_length(ALIGNED + 20 * STEP, STEP));
    let usage = allocator.usage();
    assert_eq!(2, usage.free_runs());
    assert_eq!(STEP, usage.used());
    assert!(usage.fragmentation() > 0.0 && usage.fragmentation() < 1.0);
}

#[test]
fn survives_churn() {
    let mut allocator = @@Kind@@Allocator::new();
    let mut held: Vec<Range> = Vec::new();
    let mut state: u64 = @@SEED@@;
    let mut expected = 0;
    for _step in 0..3000 {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        if held.len() < 40 || (state >> 62) != 0 {
            let run = allocator.allocate(1 + ((state >> 40) % 24) as i64).unwrap();
            for other in &held {
                assert!(!run.overlaps(*other), "{run} was handed out twice");
            }
            assert_eq!(0, run.start() % STEP);
            held.push(run);
            expected += run.length();
        } else {
            let run = held.remove(((state >> 20) % held.len() as u64) as usize);
            allocator.release(run);
            expected -= run.length();
        }
        if held.len() > 120 {
            let run = held.remove(0);
            allocator.release(run);
            expected -= run.length();
        }
        assert_eq!(expected, allocator.used());
    }
    assert_eq!(LIMIT - FIRST - expected, allocator.available());
}
