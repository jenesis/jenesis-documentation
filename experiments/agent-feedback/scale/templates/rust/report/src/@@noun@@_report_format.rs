use kestrel_units_duration::DurationUnit;

use super::@@Noun@@ReportRow;

/// How the lines of a report are written.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct @@Noun@@ReportFormat {
    unit: DurationUnit,
    decimals: u32,
    name_width: usize,
}

impl @@Noun@@ReportFormat {
    pub const DEFAULT: @@Noun@@ReportFormat =
        @@Noun@@ReportFormat { unit: DurationUnit::@@REPORT_UNIT@@, decimals: @@REPORT_DECIMALS@@, name_width: 12 };

    /// Panics where the names get no column.
    pub fn new(unit: DurationUnit, decimals: u32, name_width: usize) -> @@Noun@@ReportFormat {
        if name_width < 1 {
            panic!("The names need a column of at least one character");
        }
        @@Noun@@ReportFormat { unit, decimals, name_width }
    }

    pub fn unit(&self) -> DurationUnit {
        self.unit
    }

    pub fn decimals(&self) -> u32 {
        self.decimals
    }

    pub fn name_width(&self) -> usize {
        self.name_width
    }

    pub fn line(&self, row: &@@Noun@@ReportRow) -> String {
        format!(
            "{} {} {} {}",
            pad(row.name(), self.name_width),
            pad_left(&row.reserved().format(self.unit, self.decimals), 10),
            pad_left(&row.reservations().to_string(), 3),
            pad_left(&Self::percent(row.utilisation()), 6)
        )
    }

    /// A share from 0 to 1 as a percentage with one decimal, as in `12.5%`.
    pub fn percent(share: f64) -> String {
        let tenths = (share * 1000.0).round() as i64;
        format!("{}.{}%", tenths / 10, tenths % 10)
    }
}

fn pad(text: &str, width: usize) -> String {
    let length = text.chars().count();
    if length >= width { text.chars().take(width).collect() } else { text.to_string() + &" ".repeat(width - length) }
}

fn pad_left(text: &str, width: usize) -> String {
    let length = text.chars().count();
    if length >= width { text.to_string() } else { " ".repeat(width - length) + text }
}
