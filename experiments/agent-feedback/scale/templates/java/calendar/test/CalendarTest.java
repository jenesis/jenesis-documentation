package kestrel.calendar.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Set;
import kestrel.calendar.Booking;
import kestrel.calendar.Calendar;
import kestrel.calendar.ConflictException;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class CalendarTest {

    @Test
    void booksAndRefusesWhatIsTaken() {
        Calendar calendar = new Calendar();
        Booking morning = calendar.book("room", Range.of(540, 600));
        assertEquals("room", morning.resource());
        ConflictException conflict = assertThrows(ConflictException.class, () -> calendar.book("room", Range.of(590, 620)));
        assertEquals(Range.of(590, 620), conflict.interval());
        assertEquals("room", conflict.resource());
        calendar.book("hall", Range.of(590, 620));
        assertThrows(IllegalArgumentException.class, () -> calendar.book("room", Range.of(700, 700)));
        assertEquals(2, calendar.count());
        assertEquals(Set.of("hall", "room"), calendar.resources());
    }

    @Test
    void aBookingMayStartWhereAnotherEnds() {
        Calendar calendar = new Calendar();
        calendar.book("room", Range.of(540, 600));
        calendar.book("room", Range.of(600, 660));
        assertTrue(calendar.isBusyThroughout("room", Range.of(540, 660)));
        assertFalse(calendar.isBusyThroughout("room", Range.of(540, 661)));
        assertFalse(calendar.isFree("room", Range.of(659, 700)));
        assertTrue(calendar.isFree("room", Range.of(660, 700)));
    }

    @Test
    void cancellingFreesTheInterval() {
        Calendar calendar = new Calendar();
        Booking first = calendar.book("room", Range.of(540, 600));
        Booking second = calendar.book("room", Range.of(630, 690));
        assertTrue(calendar.cancel(first));
        assertFalse(calendar.cancel(first));
        assertTrue(calendar.isFree("room", Range.of(540, 600)));
        assertEquals(List.of(second), calendar.bookings("room"));
        assertTrue(calendar.cancel(second));
        assertTrue(calendar.resources().isEmpty());
    }

    @Test
    void listsFreeTimeInAWindow() {
        Calendar calendar = new Calendar();
        calendar.book("room", Range.of(540, 600));
        calendar.book("room", Range.of(720, 780));
        assertEquals(List.of(Range.of(480, 540), Range.of(600, 720), Range.of(780, 1020)),
                calendar.free("room", Range.of(480, 1020)).ranges());
        assertEquals(List.of(Range.of(480, 1020)), calendar.free("hall", Range.of(480, 1020)).ranges());@@CALENDAR_WINDOW@@
    }

    @Test
    void keepsManyResourcesApart() {
        Calendar calendar = new Calendar();
        for (int resource = 0; resource < 40; resource++) {
            for (int slot = 0; slot < 60; slot++) {
                long start = slot * 30L + (slot % 2 == 0 ? 0 : resource % 7);
                calendar.book("r" + resource, Range.of(start, slot * 30L + 25));
            }
        }
        assertEquals(2400, calendar.count());
        for (int resource = 0; resource < 40; resource++) {
            List<Booking> held = calendar.bookings("r" + resource);
            assertEquals(60, held.size());
            for (int slot = 1; slot < 60; slot++) {
                assertTrue(held.get(slot - 1).interval().end() <= held.get(slot).interval().start());
            }
            assertEquals(60, calendar.busy("r" + resource).size());
        }
    }
}
