package kestrel.planner.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.calendar.Calendar;
import kestrel.planner.Planner;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class OccupancyOrderTest {

    private static final Range DAY = Range.of(480, 1080);

    @Test
    void aLaterBookingEnteredFirstJoinsTheOneBeforeIt() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(600, 660));
        calendar.book("room", Range.of(540, 600));
        assertEquals(List.of(Range.of(540, 660)), planner.occupiedBlocks("room", DAY));
        assertTrue(planner.isOccupiedThroughout("room", Range.of(540, 660)));
        assertTrue(planner.isOccupiedThroughout("room", Range.of(590, 610)));
        assertEquals(Range.of(540, 660), planner.longestOccupied("room", DAY).orElseThrow());
    }

    @Test
    void aBookingThatFillsAGapJoinsBothNeighbours() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(540, 600));
        calendar.book("room", Range.of(660, 720));
        calendar.book("room", Range.of(600, 660));
        assertEquals(List.of(Range.of(540, 720)), planner.occupiedBlocks("room", DAY));
        assertEquals(1, planner.occupancy("room", DAY).blocks().size());
        assertEquals(Range.of(540, 720), planner.longestOccupied("room", DAY).orElseThrow());
        assertTrue(planner.isOccupiedThroughout("room", Range.of(540, 720)));
    }

    @Test
    void resourcesUsedOneAfterAnotherFormOneBlock() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(540, 600));
        calendar.book("hall", Range.of(600, 660));
        calendar.book("attic", Range.of(660, 700));
        assertEquals(List.of(Range.of(540, 660)), planner.occupiedBlocks(List.of("room", "hall"), DAY));
        assertEquals(List.of(Range.of(540, 660)), planner.occupiedBlocks(List.of("hall", "room"), DAY));
        assertEquals(List.of(Range.of(540, 700)), planner.occupiedBlocks(List.of("attic", "hall", "room"), DAY));
    }

    @Test
    void theOrderOfBookingsDoesNotChangeTheBlocks() {
        Calendar forwards = new Calendar();
        Calendar backwards = new Calendar();
        for (int slot = 0; slot < 16; slot++) {
            if (slot % 5 != 4) {
                forwards.book("room", Range.ofLength(480 + slot * 30L, 30));
                backwards.book("room", Range.ofLength(480 + (15 - slot) * 30L, 30));
            }
        }
        assertEquals(new Planner(forwards).occupiedBlocks("room", DAY).size(), 4);
        assertEquals(new Planner(forwards).occupiedBlocks("room", DAY).stream().mapToLong(Range::length).sum(),
                new Planner(backwards).occupiedBlocks("room", DAY).stream().mapToLong(Range::length).sum());
        assertEquals(4, new Planner(backwards).occupiedBlocks("room", DAY).size());
    }
}
