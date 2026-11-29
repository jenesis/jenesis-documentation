use std::panic::{AssertUnwindSafe, catch_unwind};

use @@CRATE@@::{@@Name@@FrameReader, @@Name@@FrameWriter};

fn panics<T>(action: impl FnOnce() -> T) -> bool {
    catch_unwind(AssertUnwindSafe(action)).is_err()
}

fn noise(length: usize, seed: u64) -> Vec<u8> {
    let mut bytes = vec![0; length];
    let mut state = seed;
    for byte in bytes.iter_mut() {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        *byte = (state >> 56) as u8;
    }
    bytes
}

#[test]
fn reads_back_what_was_written() {
    let mut writer = @@Name@@FrameWriter::new();
    let mut payloads = Vec::new();
    for frame in 0..400 {
        let payload = noise(frame * 7 % 700, @@SEED@@ + frame as u64);
        writer.write(&payload);
        payloads.push(payload);
    }
    assert_eq!(400, writer.frames());
    let read = @@Name@@FrameReader::new(&writer.to_byte_array()).read_all().unwrap();
    assert_eq!(400, read.len());
    for frame in 0..400 {
        assert_eq!(payloads[frame], read[frame]);
    }
}

#[test]
fn writes_the_layout_it_documents() {
    let bytes = @@Name@@FrameWriter::new().write(&[]).write(&noise(200, 1)).to_byte_array();
    let trailer = @@TRAILER@@;
    assert_eq!(1 + trailer + 2 + 200 + trailer, bytes.len());
    assert_eq!(0, bytes[0]);
    assert_eq!(0xC8, bytes[1 + trailer]);
    assert_eq!(1, bytes[2 + trailer]);
}

#[test]
fn names_the_frame_that_is_damaged() {
    let mut writer = @@Name@@FrameWriter::new();
    writer.write(&noise(40, 1)).write(&noise(50, 2)).write(&noise(60, 3));
    let bytes = writer.to_byte_array();
    let second = 1 + 40 + @@TRAILER@@;
    for at in second + 1..second + 1 + 50 + @@TRAILER@@ {
        let mut damaged = bytes.clone();
        damaged[at] ^= 0x10;
        let mut reader = @@Name@@FrameReader::new(&damaged);
        assert_eq!(40, reader.next().unwrap().len());
        let refused = reader.next().unwrap_err();
        assert_eq!(second, refused.offset());
    }
}

#[test]
fn refuses_what_is_cut_off_or_too_long() {
    let bytes = @@Name@@FrameWriter::new().write(&noise(300, 4)).to_byte_array();
    for length in (1..bytes.len()).step_by(11) {
        let mut reader = @@Name@@FrameReader::new(&bytes[..length]);
        assert!(reader.next().is_err());
    }
    assert!(!@@Name@@FrameReader::new(&[]).has_next());
    assert!(panics(|| {
        @@Name@@FrameWriter::new().write(&vec![0; @@Name@@FrameWriter::MAX_PAYLOAD + 1]);
    }));
    assert!(@@Name@@FrameReader::new(&[0xFF, 0xFF, 0xFF, 0xFF, 1]).next().is_err());
}
