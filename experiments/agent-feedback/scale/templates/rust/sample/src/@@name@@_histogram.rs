/// Counts how often each of a number of outcomes was drawn, and measures how far the counts are from expected
/// ones.
#[derive(Debug, Clone)]
pub struct @@Name@@Histogram {
    counts: Vec<i64>,
    total: i64,
}

impl @@Name@@Histogram {
    /// Panics where there is no outcome.
    pub fn new(outcomes: usize) -> @@Name@@Histogram {
        if outcomes < 1 {
            panic!("There is at least one outcome, not {outcomes}");
        }
        @@Name@@Histogram { counts: vec![0; outcomes], total: 0 }
    }

    pub fn record(&mut self, outcome: usize) {
        self.counts[outcome] += 1;
        self.total += 1;
    }

    pub fn count(&self, outcome: usize) -> i64 {
        self.counts[outcome]
    }

    pub fn total(&self) -> i64 {
        self.total
    }

    /// The share of the draws that gave the outcome, from 0 to 1.
    pub fn share(&self, outcome: usize) -> f64 {
        if self.total == 0 { 0.0 } else { self.counts[outcome] as f64 / self.total as f64 }
    }

    /// Pearson's chi-squared statistic of the counts against the shares expected of them, which are scaled to add
    /// up to one. An outcome that is expected never and was drawn makes the statistic infinite. Panics where a
    /// share is not given for each outcome.
    pub fn chi_squared(&self, expected: &[f64]) -> f64 {
        if expected.len() != self.counts.len() {
            panic!("A share is expected of each of the {} outcomes", self.counts.len());
        }
        let mut sum = 0.0;
        for share in expected {
            sum += share;
        }
        let mut statistic = 0.0;
        for i in 0..self.counts.len() {
            let wanted = expected[i] / sum * self.total as f64;
            let off = self.counts[i] as f64 - wanted;
            if wanted > 0.0 {
                statistic += off * off / wanted;
            } else if self.counts[i] > 0 {
                return f64::INFINITY;
            }
        }
        statistic
    }
}
