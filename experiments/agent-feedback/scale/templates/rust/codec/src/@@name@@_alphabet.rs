//! The @@TITLE@@ alphabet: @@BITS@@ bits a character.

pub(super) const CHARACTERS: &[u8] = b"@@ALPHABET@@";
pub(super) const BITS: u32 = @@BITS@@;
pub(super) const PADDED: bool = @@PADDED@@;
pub(super) const CASE_SENSITIVE: bool = @@CASE_SENSITIVE@@;
pub(super) const PADDING: char = '=';

const VALUES: [i8; 128] = values();

const fn values() -> [i8; 128] {
    let mut values = [-1; 128];
    let mut i = 0;
    while i < CHARACTERS.len() {
        let character = CHARACTERS[i];
        values[character as usize] = i as i8;
        if !CASE_SENSITIVE {
            values[character.to_ascii_lowercase() as usize] = i as i8;
            values[character.to_ascii_uppercase() as usize] = i as i8;
        }
        i += 1;
    }
    values
}

pub(super) fn character(value: u32) -> char {
    CHARACTERS[value as usize] as char
}

/// The value of a character, or nothing where the alphabet does not hold it.
pub(super) fn value(character: char) -> Option<u32> {
    if (character as u32) < 128 { u32::try_from(VALUES[character as usize]).ok() } else { None }
}
