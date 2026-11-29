package @@PKG@@;

/** Thrown for a text that is no @@TITLE@@ encoding. */
public final class @@Name@@Exception extends IllegalArgumentException {

    private static final long serialVersionUID = 1L;

    private final int position;

    public @@Name@@Exception(String message, int position) {
        super(message + " at position " + position);
        this.position = position;
    }

    /** The index of the character that could not be read. */
    public int position() {
        return position;
    }
}
