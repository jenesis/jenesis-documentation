use kestrel_range::Range;

/// How a resource is taken within a window: the blocks of uninterrupted use, and the minutes they add up to.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Occupancy {
    resource: String,
    window: Range,
    blocks: Vec<Range>,
    occupied: i64,
}

impl Occupancy {
    pub fn new(resource: impl Into<String>, window: Range, blocks: Vec<Range>, occupied: i64) -> Occupancy {
        Occupancy { resource: resource.into(), window, blocks, occupied }
    }

    pub fn resource(&self) -> &str {
        &self.resource
    }

    pub fn window(&self) -> Range {
        self.window
    }

    pub fn blocks(&self) -> &[Range] {
        &self.blocks
    }

    pub fn occupied(&self) -> i64 {
        self.occupied
    }

    /// The share of the window that is taken, from 0 to 1.
    pub fn utilisation(&self) -> f64 {
        if self.window.is_empty() { 0.0 } else { self.occupied as f64 / self.window.length() as f64 }
    }
}
