package kestrel.calendar;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import kestrel.range.Range;
import kestrel.rangeset.RangeSet;

/**
 * The bookings of a number of resources. Time is counted in minutes from an origin the caller chooses, and an
 * interval holds its first minute but not its last, so that a booking may start in the minute another one ends.
 */
public final class Calendar {

    private final Map<String, RangeSet> busy = new TreeMap<>();
    private final Map<Long, Booking> bookings = new LinkedHashMap<>();
    private long nextId = 1;

    /** Takes the resource for the interval, or throws a {@link ConflictException} where it is taken already. */
    public Booking book(String resource, Range interval) {
        if (interval.isEmpty()) {
            throw new IllegalArgumentException("A booking needs at least a minute");
        }
        RangeSet taken = busy(resource);
        if (taken.intersects(interval)) {
            throw new ConflictException(resource, interval);
        }
        Booking booking = new Booking(nextId++, resource, interval);
        busy.put(resource, taken.add(interval));
        bookings.put(booking.id(), booking);
        return booking;
    }

    /** Gives the booking up. Answers whether it was held. */
    public boolean cancel(Booking booking) {
        if (!bookings.remove(booking.id(), booking)) {
            return false;
        }
        RangeSet left = busy(booking.resource()).remove(booking.interval());
        if (left.isEmpty()) {
            busy.remove(booking.resource());
        } else {
            busy.put(booking.resource(), left);
        }
        return true;
    }

    /** The minutes the resource is taken. */
    public RangeSet busy(String resource) {
        return busy.getOrDefault(resource, RangeSet.empty());
    }

    /** The minutes of the window in which the resource is not taken. */
    public RangeSet free(String resource, Range window) {
        return busy(resource).complement(window);
    }

    public boolean isFree(String resource, Range interval) {
        return !busy(resource).intersects(interval);
    }

    /** Whether the resource is taken in every minute of the interval. */
    public boolean isBusyThroughout(String resource, Range interval) {
        return busy(resource).encloses(interval);
    }

    /** The bookings of the resource, the earliest first. */
    public List<Booking> bookings(String resource) {
        List<Booking> held = new ArrayList<>();
        for (Booking booking : bookings.values()) {
            if (booking.resource().equals(resource)) {
                held.add(booking);
            }
        }
        held.sort(Comparator.comparing(Booking::interval));
        return held;
    }

    public int count() {
        return bookings.size();
    }

    /** The resources that hold a booking. */
    public Set<String> resources() {
        return Collections.unmodifiableSet(busy.keySet());
    }
}
