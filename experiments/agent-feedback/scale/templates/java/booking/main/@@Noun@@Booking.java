package @@PKG@@;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import kestrel.calendar.Booking;
import kestrel.calendar.Calendar;
import kestrel.planner.Planner;
import kestrel.planner.SlotRequest;
import kestrel.range.Range;

/** Reserves @@nouns@@ in slots of @@SLOT@@ minutes. */
public final class @@Noun@@Booking {

    /** The length of a slot in minutes; every reservation starts on a slot and takes a whole number of them. */
    public static final long SLOT = @@SLOT@@;

    private final Calendar calendar = new Calendar();
    private final Planner planner = new Planner(calendar);
    private final Map<String, @@Noun@@> @@nouns@@ = new TreeMap<>();

    public @@Noun@@ add(String name, int capacity) {
        @@Noun@@ @@noun@@ = new @@Noun@@(name, capacity);
        if (@@nouns@@.putIfAbsent(name, @@noun@@) != null) {
            throw new IllegalArgumentException("There is a @@noun@@ named " + name + " already");
        }
        return @@noun@@;
    }

    public List<@@Noun@@> @@nouns@@() {
        return List.copyOf(@@nouns@@.values());
    }

    /** Reserves a @@noun@@ from the minute {@code start} for a number of slots. */
    public Booking reserve(String name, long start, int slots) {
        if (!@@nouns@@.containsKey(name)) {
            throw new IllegalArgumentException("There is no @@noun@@ named " + name);
        }
        if (start % SLOT != 0) {
            throw new IllegalArgumentException("A reservation starts on a slot of " + SLOT + " minutes, not at " + start);
        }
        if (slots < 1) {
            throw new IllegalArgumentException("A reservation takes at least one slot");
        }
        return calendar.book(name, Range.ofLength(start, slots * SLOT));
    }

    /**
     * Reserves the earliest free interval of the given number of slots in the window. Of the @@nouns@@ that take at
     * least {@code capacity} @@CAPACITY_OF@@ and are free that early, the smallest is chosen.
     */
    public Optional<Booking> reserveFirstAvailable(int slots, Range window, int capacity) {
        Range aligned = Range.of(Math.ceilDiv(window.start(), SLOT) * SLOT, Math.max(
                Math.ceilDiv(window.start(), SLOT) * SLOT, Math.floorDiv(window.end(), SLOT) * SLOT));
        List<@@Noun@@> candidates = new ArrayList<>();
        for (@@Noun@@ @@noun@@ : @@nouns@@.values()) {
            if (@@noun@@.capacity() >= capacity) {
                candidates.add(@@noun@@);
            }
        }
        candidates.sort(Comparator.comparingInt(@@Noun@@::capacity).thenComparing(@@Noun@@::name));
        @@Noun@@ chosen = null;
        Range earliest = null;
        for (@@Noun@@ candidate : candidates) {
            Optional<Range> slot = firstAlignedSlot(candidate.name(), slots * SLOT, aligned);
            if (slot.isPresent() && (earliest == null || slot.get().start() < earliest.start())) {
                chosen = candidate;
                earliest = slot.get();
            }
        }
        return chosen == null ? Optional.empty() : Optional.of(calendar.book(chosen.name(), earliest));
    }

    public boolean release(Booking booking) {
        return calendar.cancel(booking);
    }

    /** The blocks of uninterrupted use of a @@noun@@ within the window. */
    public List<Range> occupied(String name, Range window) {
        return planner.occupiedBlocks(name, window);
    }

    /** The share of the window that the @@nouns@@ are reserved, averaged over all of them. */
    public double utilisation(Range window) {
        if (@@nouns@@.isEmpty()) {
            return 0;
        }
        double total = 0;
        for (String name : @@nouns@@.keySet()) {
            total += planner.utilisation(name, window);
        }
        return total / @@nouns@@.size();
    }

    public Calendar calendar() {
        return calendar;
    }

    public Planner planner() {
        return planner;
    }

    private Optional<Range> firstAlignedSlot(String name, long duration, Range window) {
        for (Range free : calendar.free(name, window)) {
            long start = Math.ceilDiv(free.start(), SLOT) * SLOT;
            if (start + duration <= free.end()) {
                return Optional.of(Range.ofLength(start, duration));
            }
        }
        // The planner is asked last: it answers for a window that no slot boundary cuts.
        return planner.earliestSlot(new SlotRequest(List.of(name), duration, window))
                .filter(slot -> slot.start() % SLOT == 0);
    }
}
