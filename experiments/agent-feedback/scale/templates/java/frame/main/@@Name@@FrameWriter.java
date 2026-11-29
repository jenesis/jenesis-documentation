package @@PKG@@;

import java.io.ByteArrayOutputStream;
import @@CRC_PKG@@.@@Name@@;
import @@CRC_PKG@@.@@Name@@Trailer;

/**
 * Writes payloads as frames: the length of the payload as a variable-length number of seven bits a byte, the lowest
 * first, then the payload, then its @@TITLE@@ checksum.
 */
public final class @@Name@@FrameWriter {

    /** The longest payload a frame may carry. */
    public static final int MAX_PAYLOAD = @@MAX_PAYLOAD@@;

    private final ByteArrayOutputStream out = new ByteArrayOutputStream();
    private int frames;

    public @@Name@@FrameWriter write(byte[] payload) {
        if (payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("A frame carries at most " + MAX_PAYLOAD + " bytes, not " + payload.length);
        }
        int length = payload.length;
        while (length >= 0x80) {
            out.write(length & 0x7F | 0x80);
            length >>>= 7;
        }
        out.write(length);
        out.write(payload, 0, payload.length);
        byte[] trailer = new byte[@@Name@@Trailer.LENGTH];
        @@Name@@Trailer.write(@@Name@@.of(payload), trailer, 0);
        out.write(trailer, 0, trailer.length);
        frames++;
        return this;
    }

    /** The number of frames written. */
    public int frames() {
        return frames;
    }

    public byte[] toByteArray() {
        return out.toByteArray();
    }
}
