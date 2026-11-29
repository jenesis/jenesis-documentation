package kestrel.planner;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import kestrel.calendar.Booking;
import kestrel.calendar.Calendar;
import kestrel.range.Range;
import kestrel.rangeset.RangeSet;
import kestrel.rangeset.RangeSets;

/** Answers questions about a calendar: when resources are taken, and when they are free together. */
public final class Planner {

    private final Calendar calendar;

    public Planner(Calendar calendar) {
        this.calendar = calendar;
    }

    public Calendar calendar() {
        return calendar;
    }

    /** The blocks of uninterrupted use of the resource within the window, the earliest first. */
    public List<Range> occupiedBlocks(String resource, Range window) {
        return calendar.busy(resource).intersection(RangeSet.of(window)).ranges();
    }

    /** The blocks of the window in which at least one of the resources is in use, the earliest first. */
    public List<Range> occupiedBlocks(Collection<String> resources, Range window) {
        List<RangeSet> busy = new ArrayList<>();
        for (String resource : resources) {
            busy.add(calendar.busy(resource));
        }
        return RangeSets.unionAll(busy).intersection(RangeSet.of(window)).ranges();
    }

    /** Whether the resource is in use in every minute of the interval. */
    public boolean isOccupiedThroughout(String resource, Range interval) {
        return calendar.isBusyThroughout(resource, interval);
    }

    /** The longest block of uninterrupted use of the resource within the window. */
    public Optional<Range> longestOccupied(String resource, Range window) {
        return RangeSets.longest(calendar.busy(resource).intersection(RangeSet.of(window)));
    }

    public Occupancy occupancy(String resource, Range window) {
        List<Range> blocks = occupiedBlocks(resource, window);
        long occupied = 0;
        for (Range block : blocks) {
            occupied += block.length();
        }
        return new Occupancy(resource, window, blocks, occupied);
    }

    public double utilisation(String resource, Range window) {
        return occupancy(resource, window).utilisation();
    }

    /** The earliest interval of the requested duration in which every requested resource is free. */
    public Optional<Range> earliestSlot(SlotRequest request) {
        List<RangeSet> free = new ArrayList<>();
        for (String resource : request.resources()) {
            free.add(calendar.free(resource, request.window()));
        }
        return RangeSets.firstFit(RangeSets.intersectionAll(free), request.duration());
    }

    /** Books the earliest slot of the request on every resource it names; nothing is booked where there is none. */
    public List<Booking> reserveEarliest(SlotRequest request) {
        Optional<Range> slot = earliestSlot(request);
        List<Booking> booked = new ArrayList<>();
        if (slot.isPresent()) {
            for (String resource : request.resources()) {
                booked.add(calendar.book(resource, slot.get()));
            }
        }
        return booked;
    }
}
