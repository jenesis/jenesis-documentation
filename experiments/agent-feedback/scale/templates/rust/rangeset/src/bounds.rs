//! Binary searches over an ascending slice of whole numbers.

/// The index of the first key that is not less than `key`, or the length where every key is less.
pub(super) fn lower(keys: &[i64], key: i64) -> usize {
    let mut low = 0;
    let mut high = keys.len();
    while low < high {
        let middle = (low + high) >> 1;
        if keys[middle] < key {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    low
}

/// The index of the first key that is greater than `key`, or the length where none is.
pub(super) fn upper(keys: &[i64], key: i64) -> usize {
    let mut low = 0;
    let mut high = keys.len();
    while low < high {
        let middle = (low + high) >> 1;
        if keys[middle] <= key {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    low
}
