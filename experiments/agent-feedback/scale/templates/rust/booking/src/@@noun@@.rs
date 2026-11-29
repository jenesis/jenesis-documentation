/// A @@noun@@ that can be reserved, and how many @@CAPACITY_OF@@ it takes.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct @@Noun@@ {
    name: String,
    capacity: i32,
}

impl @@Noun@@ {
    /// Panics for a blank name and for a capacity below one.
    pub fn new(name: impl Into<String>, capacity: i32) -> @@Noun@@ {
        let name = name.into();
        if name.trim().is_empty() {
            panic!("A @@noun@@ needs a name");
        }
        if capacity < 1 {
            panic!("A @@noun@@ takes at least one of its @@CAPACITY_OF@@, not {capacity}");
        }
        @@Noun@@ { name, capacity }
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn capacity(&self) -> i32 {
        self.capacity
    }
}
