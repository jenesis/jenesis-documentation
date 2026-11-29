package @@PKG@@;

/** Thrown where no run of free @@things@@ is long enough for a request. */
public final class @@Kind@@ExhaustedException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final long requested;

    public @@Kind@@ExhaustedException(long requested, long available) {
        super("No " + requested + " consecutive @@things@@ are free; " + available + " are free in all");
        this.requested = requested;
    }

    public long requested() {
        return requested;
    }
}
