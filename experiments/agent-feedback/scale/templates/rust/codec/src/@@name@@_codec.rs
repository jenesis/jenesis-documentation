//! Encodes bytes as @@TITLE@@ text and decodes them again.

use super::@@Name@@Error;
use super::@@name@@_alphabet as alphabet;

pub fn encode(bytes: &[u8]) -> String {
    let mut text = String::with_capacity(encoded_length(bytes.len()));
    let mut buffer: u32 = 0;
    let mut bits: u32 = 0;
    for &value in bytes {
        buffer = buffer << 8 | u32::from(value);
        bits += 8;
        while bits >= alphabet::BITS {
            bits -= alphabet::BITS;
            text.push(alphabet::character(buffer >> bits & mask()));
        }
        buffer &= (1 << bits) - 1;
    }
    if bits > 0 {
        text.push(alphabet::character(buffer << (alphabet::BITS - bits) & mask()));
    }
    if alphabet::PADDED {
        while text.len() % group() != 0 {
            text.push(alphabet::PADDING);
        }
    }
    text
}

pub fn decode(text: &str) -> Result<Vec<u8>, @@Name@@Error> {
    let characters: Vec<char> = text.chars().collect();
    let mut end = characters.len();
    if alphabet::PADDED {
        if end % group() != 0 {
            return Err(@@Name@@Error::new(format!("The text is not padded to groups of {}", group()), end));
        }
        while end > 0 && characters[end - 1] == alphabet::PADDING {
            end -= 1;
        }
    }
    let mut bytes = Vec::with_capacity(end * alphabet::BITS as usize / 8);
    let mut buffer: u32 = 0;
    let mut bits: u32 = 0;
    for (i, &character) in characters[..end].iter().enumerate() {
        let Some(value) = alphabet::value(character) else {
            return Err(@@Name@@Error::new(format!("Not a character of the alphabet: {character}"), i));
        };
        buffer = buffer << alphabet::BITS | value;
        bits += alphabet::BITS;
        if bits >= 8 {
            bits -= 8;
            bytes.push((buffer >> bits) as u8);
            buffer &= (1 << bits) - 1;
        }
    }
    if bits >= alphabet::BITS || buffer != 0 {
        return Err(@@Name@@Error::new("The text ends inside a byte", end));
    }
    Ok(bytes)
}

/// The number of characters `length` bytes are written with.
pub fn encoded_length(length: usize) -> usize {
    let characters = (length * 8 + alphabet::BITS as usize - 1) / alphabet::BITS as usize;
    if alphabet::PADDED { (characters + group() - 1) / group() * group() } else { characters }
}

pub fn is_valid(text: &str) -> bool {
    decode(text).is_ok()
}

fn mask() -> u32 {
    (1 << alphabet::BITS) - 1
}

/// The number of characters that hold a whole number of bytes.
fn group() -> usize {
    match alphabet::BITS {
        5 => 8,
        6 => 4,
        _ => 2,
    }
}
