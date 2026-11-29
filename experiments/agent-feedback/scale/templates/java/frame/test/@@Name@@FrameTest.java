package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import @@PKG@@.@@Name@@FrameException;
import @@PKG@@.@@Name@@FrameReader;
import @@PKG@@.@@Name@@FrameWriter;
import org.junit.jupiter.api.Test;

class @@Name@@FrameTest {

    private static byte[] noise(int length, long seed) {
        byte[] bytes = new byte[length];
        long state = seed;
        for (int i = 0; i < length; i++) {
            state = state * 6364136223846793005L + 1442695040888963407L;
            bytes[i] = (byte) (state >>> 56);
        }
        return bytes;
    }

    @Test
    void readsBackWhatWasWritten() {
        @@Name@@FrameWriter writer = new @@Name@@FrameWriter();
        List<byte[]> payloads = new ArrayList<>();
        for (int frame = 0; frame < 400; frame++) {
            byte[] payload = noise(frame * 7 % 700, @@SEED@@L + frame);
            payloads.add(payload);
            writer.write(payload);
        }
        assertEquals(400, writer.frames());
        List<byte[]> read = new @@Name@@FrameReader(writer.toByteArray()).readAll();
        assertEquals(400, read.size());
        for (int frame = 0; frame < 400; frame++) {
            assertArrayEquals(payloads.get(frame), read.get(frame));
        }
    }

    @Test
    void writesTheLayoutItDocuments() {
        byte[] bytes = new @@Name@@FrameWriter().write(new byte[0]).write(noise(200, 1)).toByteArray();
        int trailer = @@TRAILER@@;
        assertEquals(1 + trailer + 2 + 200 + trailer, bytes.length);
        assertEquals(0, bytes[0]);
        assertEquals((byte) 0xC8, bytes[1 + trailer]);
        assertEquals(1, bytes[2 + trailer]);
    }

    @Test
    void namesTheFrameThatIsDamaged() {
        @@Name@@FrameWriter writer = new @@Name@@FrameWriter();
        writer.write(noise(40, 1)).write(noise(50, 2)).write(noise(60, 3));
        byte[] bytes = writer.toByteArray();
        int second = 1 + 40 + @@TRAILER@@;
        for (int at = second + 1; at < second + 1 + 50 + @@TRAILER@@; at++) {
            byte[] damaged = bytes.clone();
            damaged[at] ^= 0x10;
            @@Name@@FrameReader reader = new @@Name@@FrameReader(damaged);
            assertEquals(40, reader.next().length);
            @@Name@@FrameException refused = assertThrows(@@Name@@FrameException.class, reader::next);
            assertEquals(second, refused.offset());
        }
    }

    @Test
    void refusesWhatIsCutOffOrTooLong() {
        byte[] bytes = new @@Name@@FrameWriter().write(noise(300, 4)).toByteArray();
        for (int length = 1; length < bytes.length; length += 11) {
            @@Name@@FrameReader reader = new @@Name@@FrameReader(Arrays.copyOf(bytes, length));
            assertThrows(@@Name@@FrameException.class, reader::next);
        }
        assertFalse(new @@Name@@FrameReader(new byte[0]).hasNext());
        assertThrows(IllegalArgumentException.class,
                () -> new @@Name@@FrameWriter().write(new byte[@@Name@@FrameWriter.MAX_PAYLOAD + 1]));
        assertThrows(@@Name@@FrameException.class,
                () -> new @@Name@@FrameReader(new byte[] {(byte) 0xFF, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF, 1}).next());
    }
}
