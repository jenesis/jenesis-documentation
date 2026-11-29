use kestrel_range::Range;

/// A request for an interval of `duration` minutes, inside the window, in which every resource is free.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SlotRequest {
    resources: Vec<String>,
    duration: i64,
    window: Range,
}

impl SlotRequest {
    /// Panics where no resource is named and for a duration that is not positive.
    pub fn new(resources: &[&str], duration: i64, window: Range) -> SlotRequest {
        if resources.is_empty() {
            panic!("A slot is requested for at least one resource");
        }
        if duration <= 0 {
            panic!("The duration must be positive, not {duration}");
        }
        SlotRequest { resources: resources.iter().map(|resource| resource.to_string()).collect(), duration, window }
    }

    pub fn resources(&self) -> &[String] {
        &self.resources
    }

    pub fn duration(&self) -> i64 {
        self.duration
    }

    pub fn window(&self) -> Range {
        self.window
    }
}
