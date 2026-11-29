use @@RANDOM_CRATE@@::@@Name@@Random;

/// Picks an index with a probability proportional to its weight, drawn with a @@TITLE@@ generator.
#[derive(Debug, Clone)]
pub struct @@Name@@WeightedChoice {
    cumulative: Vec<f64>,
}

impl @@Name@@WeightedChoice {
    /// Panics where there are no weights, for a weight that is negative or not finite, and where the weights add
    /// up to nothing.
    pub fn new(weights: &[f64]) -> @@Name@@WeightedChoice {
        if weights.is_empty() {
            panic!("There is nothing to choose from");
        }
        let mut cumulative = Vec::with_capacity(weights.len());
        let mut total = 0.0;
        for &weight in weights {
            if !(weight >= 0.0) || weight.is_infinite() {
                panic!("A weight is a finite number that is not negative, not {weight}");
            }
            total += weight;
            cumulative.push(total);
        }
        if total <= 0.0 {
            panic!("The weights add up to nothing");
        }
        @@Name@@WeightedChoice { cumulative }
    }

    pub fn size(&self) -> usize {
        self.cumulative.len()
    }

    pub fn next(&self, random: &mut @@Name@@Random) -> usize {
        self.index_of(random.next_double() * self.cumulative[self.cumulative.len() - 1])
    }

    /// The index whose share of the total holds `point`: the first whose cumulative weight exceeds it.
    fn index_of(&self, point: f64) -> usize {
        let mut low = 0;
        let mut high = self.cumulative.len() - 1;
        while low < high {
            let middle = (low + high) >> 1;
            if self.cumulative[middle] > point {
                high = middle;
            } else {
                low = middle + 1;
            }
        }
        low
    }
}
