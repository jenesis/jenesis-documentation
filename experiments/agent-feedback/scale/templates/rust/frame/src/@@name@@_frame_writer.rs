use @@CRC_CRATE@@::{@@Name@@, @@name@@_trailer};

/// Writes payloads as frames: the length of the payload as a variable-length number of seven bits a byte, the
/// lowest first, then the payload, then its @@TITLE@@ checksum.
#[derive(Debug, Clone, Default)]
pub struct @@Name@@FrameWriter {
    out: Vec<u8>,
    frames: usize,
}

impl @@Name@@FrameWriter {
    /// The longest payload a frame may carry.
    pub const MAX_PAYLOAD: usize = @@MAX_PAYLOAD@@;

    pub fn new() -> @@Name@@FrameWriter {
        @@Name@@FrameWriter::default()
    }

    /// Writes a frame. Panics for a payload longer than [`MAX_PAYLOAD`](Self::MAX_PAYLOAD).
    pub fn write(&mut self, payload: &[u8]) -> &mut @@Name@@FrameWriter {
        if payload.len() > Self::MAX_PAYLOAD {
            panic!("A frame carries at most {} bytes, not {}", Self::MAX_PAYLOAD, payload.len());
        }
        let mut length = payload.len();
        while length >= 0x80 {
            self.out.push((length & 0x7F | 0x80) as u8);
            length >>= 7;
        }
        self.out.push(length as u8);
        self.out.extend_from_slice(payload);
        let mut trailer = [0; @@name@@_trailer::LENGTH];
        @@name@@_trailer::write(@@Name@@::of(payload), &mut trailer, 0);
        self.out.extend_from_slice(&trailer);
        self.frames += 1;
        self
    }

    /// The number of frames written.
    pub fn frames(&self) -> usize {
        self.frames
    }

    pub fn to_byte_array(&self) -> Vec<u8> {
        self.out.clone()
    }
}
