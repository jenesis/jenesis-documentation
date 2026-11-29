/// A summary of an allocator: the @@things@@ in use, those that are free, and the runs the free ones form.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct @@Kind@@Usage {
    used: i64,
    available: i64,
    free_runs: usize,
    largest_free_run: i64,
}

impl @@Kind@@Usage {
    pub fn new(used: i64, available: i64, free_runs: usize, largest_free_run: i64) -> @@Kind@@Usage {
        @@Kind@@Usage { used, available, free_runs, largest_free_run }
    }

    pub fn used(&self) -> i64 {
        self.used
    }

    pub fn available(&self) -> i64 {
        self.available
    }

    pub fn free_runs(&self) -> usize {
        self.free_runs
    }

    pub fn largest_free_run(&self) -> i64 {
        self.largest_free_run
    }

    /// How scattered the free @@things@@ are, from 0, all in one run, towards 1.
    pub fn fragmentation(&self) -> f64 {
        if self.available == 0 { 0.0 } else { 1.0 - self.largest_free_run as f64 / self.available as f64 }
    }
}
