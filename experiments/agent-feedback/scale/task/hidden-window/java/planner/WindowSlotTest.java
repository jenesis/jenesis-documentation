package kestrel.planner.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import kestrel.calendar.Booking;
import kestrel.calendar.Calendar;
import kestrel.planner.Planner;
import kestrel.planner.SlotRequest;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class WindowSlotTest {

    @Test
    void aSlotStartsAfterABookingThatIsRunningWhenTheWindowOpens() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 570));
        SlotRequest request = new SlotRequest(List.of("room"), 30, Range.of(540, 720));
        assertEquals(Range.of(570, 600), planner.earliestSlot(request).orElseThrow());
        assertEquals(List.of(Range.of(570, 720)), calendar.free("room", Range.of(540, 720)).ranges());
    }

    @Test
    void reservesAfterABookingThatIsRunningWhenTheWindowOpens() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 570));
        List<Booking> booked = planner.reserveEarliest(new SlotRequest(List.of("alice", "room"), 30, Range.of(540, 720)));
        assertEquals(2, booked.size());
        assertEquals(Range.of(570, 600), booked.get(0).interval());
        assertEquals(Range.of(570, 600), booked.get(1).interval());
        assertEquals(3, calendar.count());
        assertFalse(calendar.isFree("alice", Range.of(570, 600)));
        assertTrue(calendar.isFree("alice", Range.of(540, 570)));
    }

    @Test
    void thereIsNoSlotInAWindowThatABookingCovers() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(480, 720));
        assertTrue(planner.earliestSlot(new SlotRequest(List.of("room"), 15, Range.of(540, 660))).isEmpty());
        assertTrue(planner.reserveEarliest(new SlotRequest(List.of("room", "alice"), 15, Range.of(540, 660))).isEmpty());
        assertEquals(1, calendar.count());
    }

    @Test
    void severalResourcesAreBusyWhenTheWindowOpens() {
        Calendar calendar = new Calendar();
        Planner planner = new Planner(calendar);
        calendar.book("room", Range.of(500, 560));
        calendar.book("hall", Range.of(520, 590));
        calendar.book("alice", Range.of(600, 615));
        SlotRequest request = new SlotRequest(List.of("room", "hall", "alice"), 60, Range.of(540, 700));
        assertEquals(Range.of(615, 675), planner.earliestSlot(request).orElseThrow());
        assertEquals(Range.of(590, 600),
                planner.earliestSlot(new SlotRequest(List.of("room", "hall", "alice"), 10, Range.of(540, 700))).orElseThrow());
    }
}
