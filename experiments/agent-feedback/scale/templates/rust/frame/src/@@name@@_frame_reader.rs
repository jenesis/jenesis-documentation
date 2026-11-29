use @@CRC_CRATE@@::{@@Name@@, @@name@@_trailer};

use super::{@@Name@@FrameError, @@Name@@FrameWriter};

/// Reads the frames a [`@@Name@@FrameWriter`] wrote and checks each against its checksum.
#[derive(Debug, Clone)]
pub struct @@Name@@FrameReader<'a> {
    bytes: &'a [u8],
    position: usize,
}

impl<'a> @@Name@@FrameReader<'a> {
    pub fn new(bytes: &'a [u8]) -> @@Name@@FrameReader<'a> {
        @@Name@@FrameReader { bytes, position: 0 }
    }

    pub fn has_next(&self) -> bool {
        self.position < self.bytes.len()
    }

    /// The payload of the next frame.
    pub fn next(&mut self) -> Result<Vec<u8>, @@Name@@FrameError> {
        let start = self.position;
        let mut length = 0;
        let mut shift = 0;
        loop {
            if self.position >= self.bytes.len() {
                return Err(@@Name@@FrameError::new("The length is cut off", start));
            }
            let value = usize::from(self.bytes[self.position]);
            self.position += 1;
            length |= (value & 0x7F) << shift;
            if value < 0x80 {
                break;
            }
            shift += 7;
            if shift > 21 {
                return Err(@@Name@@FrameError::new("The length is too long", start));
            }
        }
        if length > @@Name@@FrameWriter::MAX_PAYLOAD {
            return Err(@@Name@@FrameError::new(format!("A payload of {length} bytes is too long"), start));
        }
        if self.bytes.len() - self.position < length + @@name@@_trailer::LENGTH {
            return Err(@@Name@@FrameError::new("The frame is cut off", start));
        }
        let payload = &self.bytes[self.position..self.position + length];
        if @@Name@@::of(payload) != @@name@@_trailer::read(self.bytes, self.position + length) {
            return Err(@@Name@@FrameError::new("The checksum does not match", start));
        }
        self.position += length + @@name@@_trailer::LENGTH;
        Ok(payload.to_vec())
    }

    /// The payloads of all frames that are left.
    pub fn read_all(&mut self) -> Result<Vec<Vec<u8>>, @@Name@@FrameError> {
        let mut payloads = Vec::new();
        while self.has_next() {
            payloads.push(self.next()?);
        }
        Ok(payloads)
    }
}
