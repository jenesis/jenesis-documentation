package @@PKG@@;

/** Thrown for bytes that are no sequence of frames, or for a frame whose checksum does not match. */
public final class @@Name@@FrameException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final int offset;

    public @@Name@@FrameException(String message, int offset) {
        super(message + " in the frame at byte " + offset);
        this.offset = offset;
    }

    /** Where the frame that could not be read starts. */
    public int offset() {
        return offset;
    }
}
