//! Reads and writes ranges as text: `[3,9)` or `3..9`, both without the end.

use kestrel_convert::{ConversionError, converters};

use super::Range;

pub fn parse(text: &str) -> Result<Range, ConversionError> {
    let trimmed = text.trim();
    let first;
    let second;
    if trimmed.starts_with('[') && trimmed.ends_with(')') {
        let Some(comma) = trimmed.find(',') else {
            return Err(ConversionError::new("range", format!("No comma in the range {text}"), None));
        };
        first = &trimmed[1..comma];
        second = &trimmed[comma + 1..trimmed.len() - 1];
    } else {
        let Some(dots) = trimmed.find("..") else {
            return Err(ConversionError::new("range", format!("Neither [a,b) nor a..b: {text}"), None));
        };
        first = &trimmed[..dots];
        second = &trimmed[dots + 2..];
    }
    let start = converters::standard().convert_as::<i64>("long", first)?;
    let end = converters::standard().convert_as::<i64>("long", second)?;
    if end < start {
        return Err(ConversionError::new("range", format!("A range cannot end before it starts: {text}"), None));
    }
    Ok(Range::new(start, end))
}

/// Reads ranges separated by semicolons; empty entries are skipped.
pub fn parse_all(text: &str) -> Result<Vec<Range>, ConversionError> {
    let mut ranges = Vec::new();
    for part in text.split(';') {
        if !part.trim().is_empty() {
            ranges.push(parse(part)?);
        }
    }
    Ok(ranges)
}

pub fn format(range: Range) -> String {
    format!("{}..{}", range.start(), range.end())
}

pub fn format_all(ranges: &[Range]) -> String {
    let mut text = String::new();
    for &range in ranges {
        if !text.is_empty() {
            text.push(';');
        }
        text.push_str(&format(range));
    }
    text
}
