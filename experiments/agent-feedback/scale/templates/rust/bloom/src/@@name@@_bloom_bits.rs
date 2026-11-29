/// A fixed number of bits, all clear at first.
#[derive(Debug, Clone)]
pub(super) struct @@Name@@BloomBits {
    words: Vec<u64>,
    size: usize,
}

impl @@Name@@BloomBits {
    pub(super) fn new(size: usize) -> @@Name@@BloomBits {
        if size < 1 {
            panic!("A filter needs at least one bit, not {size}");
        }
        @@Name@@BloomBits { words: vec![0; size.div_ceil(64)], size }
    }

    pub(super) fn size(&self) -> usize {
        self.size
    }

    /// Sets a bit and answers whether it was clear before.
    pub(super) fn set(&mut self, index: usize) -> bool {
        let bit = 1 << (index & 63);
        let clear = self.words[index >> 6] & bit == 0;
        self.words[index >> 6] |= bit;
        clear
    }

    pub(super) fn get(&self, index: usize) -> bool {
        self.words[index >> 6] & 1 << (index & 63) != 0
    }

    pub(super) fn cardinality(&self) -> usize {
        let mut count = 0;
        for word in &self.words {
            count += word.count_ones() as usize;
        }
        count
    }

    pub(super) fn or(&mut self, other: &@@Name@@BloomBits) {
        for i in 0..self.words.len() {
            self.words[i] |= other.words[i];
        }
    }
}
