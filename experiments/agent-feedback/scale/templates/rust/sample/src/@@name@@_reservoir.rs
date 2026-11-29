use @@RANDOM_CRATE@@::@@Name@@Random;

/// Keeps a sample of fixed size from a stream of unknown length, drawn with a @@TITLE@@ generator: after any
/// number of values, each value seen so far is in the sample with the same probability.
#[derive(Debug)]
pub struct @@Name@@Reservoir<'a> {
    sample: Vec<i64>,
    random: &'a mut @@Name@@Random,
    seen: i64,
}

impl<'a> @@Name@@Reservoir<'a> {
    /// Panics for a sample that holds no value.
    pub fn new(size: usize, random: &'a mut @@Name@@Random) -> @@Name@@Reservoir<'a> {
        if size < 1 {
            panic!("A sample holds at least one value, not {size}");
        }
        @@Name@@Reservoir { sample: vec![0; size], random, seen: 0 }
    }

    /// Panics where the stream is too long to sample.
    pub fn offer(&mut self, value: i64) {
        if self.seen < self.sample.len() as i64 {
            self.sample[self.seen as usize] = value;
        } else if self.seen < i64::from(i32::MAX) {
            let slot = self.random.next_int(self.seen as i32 + 1) as usize;
            if slot < self.sample.len() {
                self.sample[slot] = value;
            }
        } else {
            panic!("The stream is too long to sample");
        }
        self.seen += 1;
    }

    /// The number of values offered so far.
    pub fn seen(&self) -> i64 {
        self.seen
    }

    /// The sample: every value offered while fewer than its size were, and that many values afterwards.
    pub fn sample(&self) -> Vec<i64> {
        self.sample[..self.seen.min(self.sample.len() as i64) as usize].to_vec()
    }
}
