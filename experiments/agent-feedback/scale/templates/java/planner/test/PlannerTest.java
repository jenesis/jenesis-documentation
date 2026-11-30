package kestrel.planner.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.calendar.Booking;
import kestrel.calendar.Calendar;
import kestrel.planner.Occupancy;
import kestrel.planner.Planner;
import kestrel.planner.SlotRequest;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class PlannerTest {

    private static final Range DAY = Range.of(480, 1080);

    @Test
    void reportsTheBlocksOfUse() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(540, 600));
        calendar.book("room", Range.of(600, 690));
        calendar.book("room", Range.of(780, 840));
        assertEquals(List.of(Range.of(540, 690), Range.of(780, 840)), planner.occupiedBlocks("room", DAY));
        assertEquals(List.of(Range.of(570, 690), Range.of(780, 800)), planner.occupiedBlocks("room", Range.of(570, 800)));
        assertTrue(planner.isOccupiedThroughout("room", Range.of(550, 680)));
        assertFalse(planner.isOccupiedThroughout("room", Range.of(680, 790)));
        assertEquals(Range.of(540, 690), planner.longestOccupied("room", DAY).orElseThrow());
        assertTrue(planner.longestOccupied("hall", DAY).isEmpty());
    }

    @Test
    void reportsTheBlocksOfSeveralResourcesTogether() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(540, 600));
        calendar.book("room", Range.of(780, 840));
        calendar.book("hall", Range.of(570, 660));
        calendar.book("hall", Range.of(900, 960));
        assertEquals(List.of(Range.of(540, 660), Range.of(780, 840), Range.of(900, 960)),
                planner.occupiedBlocks(List.of("room", "hall"), DAY));
        assertEquals(List.of(Range.of(540, 600), Range.of(780, 840)), planner.occupiedBlocks(List.of("room", "attic"), DAY));
        assertEquals(List.of(), planner.occupiedBlocks(List.of(), DAY));
    }

    @Test
    void measuresUtilisation() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 630));
        calendar.book("room", Range.of(1000, 1200));
        Occupancy occupancy = planner.occupancy("room", DAY);
        assertEquals(230, occupancy.occupied());
        assertEquals(2, occupancy.blocks().size());
        assertEquals(230.0 / 600.0, planner.utilisation("room", DAY), 1e-12);
        assertEquals(0.0, planner.utilisation("hall", DAY), 0.0);
    }

    @Test
    void findsTheEarliestCommonSlot() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 600));
        calendar.book("projector", Range.of(570, 660));
        calendar.book("alice", Range.of(690, 720));
        SlotRequest request = new SlotRequest(List.of("room", "projector", "alice"), 45, DAY);
        assertEquals(Range.of(720, 765), planner.earliestSlot(request).orElseThrow());
        assertEquals(Range.of(660, 690),
                planner.earliestSlot(new SlotRequest(List.of("room", "projector", "alice"), 30, DAY)).orElseThrow());@@PLANNER_WINDOW@@
        assertTrue(planner.earliestSlot(new SlotRequest(List.of("room"), 500, DAY)).isEmpty());
        assertThrows(IllegalArgumentException.class, () -> new SlotRequest(List.of(), 30, DAY));
        assertThrows(IllegalArgumentException.class, () -> new SlotRequest(List.of("room"), 0, DAY));
    }

    @Test
    void reservesOnEveryResource() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 540));
        List<Booking> booked = planner.reserveEarliest(new SlotRequest(List.of("room", "alice"), 60, DAY));
        assertEquals(2, booked.size());
        assertEquals(Range.of(540, 600), booked.get(0).interval());
        assertFalse(calendar.isFree("alice", Range.of(540, 600)));
        assertTrue(planner.reserveEarliest(new SlotRequest(List.of("room", "alice"), 600, DAY)).isEmpty());
    }

    @Test
    void fillsADayWithMeetings() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        List<String> people = List.of("alice", "bob", "carol", "dave", "erin");
        int reserved = 0;
        for (int round = 0; round < 400; round++) {
            List<String> attendees = List.of(people.get(round % 5), people.get((round % 5 + 1 + round / 5 % 4) % 5));
            if (attendees.get(0).equals(attendees.get(1))) {
                continue;
            }
            SlotRequest request = new SlotRequest(attendees, 15 + round % 4 * 15, DAY);
            reserved += planner.reserveEarliest(request).isEmpty() ? 0 : 1;
        }
        assertTrue(reserved > 20, () -> "Only a few meetings were reserved");
        for (String person : people) {
            double utilisation = planner.utilisation(person, DAY);
            assertTrue(utilisation > 0.5 && utilisation <= 1.0, () -> person + " is used " + utilisation);
            long occupied = planner.occupancy(person, DAY).occupied();
            assertEquals(occupied, calendar.bookings(person).stream().mapToLong(b -> b.interval().length()).sum());
        }
    }
}
