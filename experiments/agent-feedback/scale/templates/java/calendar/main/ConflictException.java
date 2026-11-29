package kestrel.calendar;

import kestrel.range.Range;

/** Thrown where an interval cannot be booked because the resource is taken during some of it. */
public final class ConflictException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final String resource;
    private final transient Range interval;

    public ConflictException(String resource, Range interval) {
        super(resource + " is taken during " + interval);
        this.resource = resource;
        this.interval = interval;
    }

    public String resource() {
        return resource;
    }

    public Range interval() {
        return interval;
    }
}
