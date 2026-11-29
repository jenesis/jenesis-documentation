package @@PKG@@;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import @@CRC_PKG@@.@@Name@@;
import @@CRC_PKG@@.@@Name@@Trailer;

/** Reads the frames a {@link @@Name@@FrameWriter} wrote and checks each against its checksum. */
public final class @@Name@@FrameReader {

    private final byte[] bytes;
    private int position;

    public @@Name@@FrameReader(byte[] bytes) {
        this.bytes = bytes;
    }

    public boolean hasNext() {
        return position < bytes.length;
    }

    /** The payload of the next frame. */
    public byte[] next() {
        int start = position;
        int length = 0;
        int shift = 0;
        while (true) {
            if (position >= bytes.length) {
                throw new @@Name@@FrameException("The length is cut off", start);
            }
            int value = bytes[position++] & 0xFF;
            length |= (value & 0x7F) << shift;
            if (value < 0x80) {
                break;
            }
            shift += 7;
            if (shift > 21) {
                throw new @@Name@@FrameException("The length is too long", start);
            }
        }
        if (length > @@Name@@FrameWriter.MAX_PAYLOAD) {
            throw new @@Name@@FrameException("A payload of " + length + " bytes is too long", start);
        }
        if (bytes.length - position < length + @@Name@@Trailer.LENGTH) {
            throw new @@Name@@FrameException("The frame is cut off", start);
        }
        if (@@Name@@.of(bytes, position, length) != @@Name@@Trailer.read(bytes, position + length)) {
            throw new @@Name@@FrameException("The checksum does not match", start);
        }
        byte[] payload = Arrays.copyOfRange(bytes, position, position + length);
        position += length + @@Name@@Trailer.LENGTH;
        return payload;
    }

    /** The payloads of all frames that are left. */
    public List<byte[]> readAll() {
        List<byte[]> payloads = new ArrayList<>();
        while (hasNext()) {
            payloads.add(next());
        }
        return payloads;
    }
}
