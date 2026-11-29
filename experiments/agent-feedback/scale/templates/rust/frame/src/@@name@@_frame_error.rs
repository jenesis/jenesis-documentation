use std::error::Error;
use std::fmt;

/// Tells that bytes are no sequence of frames, or that the checksum of a frame does not match.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct @@Name@@FrameError {
    message: String,
    offset: usize,
}

impl @@Name@@FrameError {
    pub fn new(message: impl Into<String>, offset: usize) -> @@Name@@FrameError {
        @@Name@@FrameError { message: format!("{} in the frame at byte {offset}", message.into()), offset }
    }

    /// Where the frame that could not be read starts.
    pub fn offset(&self) -> usize {
        self.offset
    }
}

impl fmt::Display for @@Name@@FrameError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for @@Name@@FrameError {}
