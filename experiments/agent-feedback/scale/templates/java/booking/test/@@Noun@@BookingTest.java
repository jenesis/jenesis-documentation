package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import kestrel.calendar.Booking;
import kestrel.calendar.ConflictException;
import @@PKG@@.@@Noun@@Booking;
import @@PKG@@.@@Noun@@Schedule;
import kestrel.range.Range;
import org.junit.jupiter.api.Test;

class @@Noun@@BookingTest {

    private static final long SLOT = @@Noun@@Booking.SLOT;
    private static final Range DAY = Range.of(480, 480 + 40 * SLOT);

    private static @@Noun@@Booking three() {
        @@Noun@@Booking booking = new @@Noun@@Booking();
        booking.add("@@A@@", 2);
        booking.add("@@B@@", 6);
        booking.add("@@C@@", 12);
        return booking;
    }

    @Test
    void reservesWholeSlots() {
        @@Noun@@Booking booking = three();
        Booking held = booking.reserve("@@A@@", 480, 3);
        assertEquals(Range.of(480, 480 + 3 * SLOT), held.interval());
        assertThrows(ConflictException.class, () -> booking.reserve("@@A@@", 480 + SLOT, 1));
        assertThrows(IllegalArgumentException.class, () -> booking.reserve("@@A@@", 481, 1));
        assertThrows(IllegalArgumentException.class, () -> booking.reserve("@@A@@", 480, 0));
        assertThrows(IllegalArgumentException.class, () -> booking.reserve("nowhere", 480, 1));
        assertThrows(IllegalArgumentException.class, () -> booking.add("@@A@@", 4));
        assertEquals(3, booking.@@nouns@@().size());
    }

    @Test
    void choosesTheSmallestThatIsFreeEarliest() {
        @@Noun@@Booking booking = three();
        assertEquals("@@B@@", booking.reserveFirstAvailable(2, DAY, 4).orElseThrow().resource());
        assertEquals("@@C@@", booking.reserveFirstAvailable(2, DAY, 4).orElseThrow().resource());
        Booking third = booking.reserveFirstAvailable(2, DAY, 4).orElseThrow();
        assertEquals("@@B@@", third.resource());
        assertEquals(480 + 2 * SLOT, third.interval().start());
        assertEquals(Optional.empty(), booking.reserveFirstAvailable(2, DAY, 13));
        assertEquals(Optional.empty(), booking.reserveFirstAvailable(41, DAY, 1));
    }

    @Test
    void alignsAWindowToSlots() {
        @@Noun@@Booking booking = three();
        Booking held = booking.reserveFirstAvailable(1, Range.of(481, 480 + 5 * SLOT + 1), 1).orElseThrow();
        assertEquals(480 + SLOT, held.interval().start());
        assertEquals(0, held.interval().start() % SLOT);
    }

    @Test
    void releasingMakesRoomAgain() {
        @@Noun@@Booking booking = three();
        Booking first = booking.reserve("@@A@@", 480, 2);
        booking.reserve("@@A@@", 480 + 4 * SLOT, 2);
        assertTrue(booking.release(first));
        assertFalse(booking.release(first));
        assertEquals(List.of(Range.of(480 + 4 * SLOT, 480 + 6 * SLOT)), booking.occupied("@@A@@", DAY));
        assertEquals(2.0 / 40 / 3, booking.utilisation(DAY), 1e-12);
    }

    @Test
    void fillsTheDay() {
        @@Noun@@Booking booking = three();
        int reserved = 0;
        for (int request = 0; request < 300; request++) {
            reserved += booking.reserveFirstAvailable(1 + request % 3, DAY, 1 + request % 12).isPresent() ? 1 : 0;
        }
        assertTrue(reserved >= 40, "Only " + reserved + " reservations");
        assertTrue(booking.utilisation(DAY) > 0.8);
        assertEquals(reserved, @@Noun@@Schedule.agenda(booking).size());
        assertEquals(reserved, booking.calendar().count());
    }

    @Test
    void writesAnAgenda() {
        @@Noun@@Booking booking = three();
        booking.reserve("@@B@@", 540, 1);
        booking.reserve("@@A@@", 0, 1);
        assertEquals("00:00-" + @@Noun@@Schedule.clock(SLOT) + " @@A@@", @@Noun@@Schedule.agenda(booking).get(0));
        assertEquals("09:00-" + @@Noun@@Schedule.clock(540 + SLOT) + " @@B@@", @@Noun@@Schedule.agenda(booking).get(1));
        assertEquals("23:59", @@Noun@@Schedule.clock(-1));
        assertEquals("00:05", @@Noun@@Schedule.clock(1445));
    }
}
