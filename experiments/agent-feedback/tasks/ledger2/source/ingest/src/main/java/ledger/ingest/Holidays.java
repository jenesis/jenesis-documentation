package ledger.ingest;

import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.MonthDay;
import java.util.List;

/**
 * The days on which no order is booked: an order dated on one is booked on the next working day.
 */
public final class Holidays {

    private static final List<MonthDay> FIXED = List.of(
            MonthDay.of(1, 1), MonthDay.of(5, 1), MonthDay.of(10, 3), MonthDay.of(12, 25), MonthDay.of(12, 26));

    private Holidays() {
    }

    public static LocalDate bookingDay(LocalDate date) {
        LocalDate day = date;
        while (closed(day)) {
            day = day.plusDays(1);
        }
        return day;
    }

    static boolean closed(LocalDate day) {
        if (day.getDayOfWeek() == DayOfWeek.SUNDAY) {
            return true;
        }
        for (MonthDay holiday : FIXED) {
            if (holiday.equals(MonthDay.from(day))) {
                return true;
            }
        }
        return day.equals(easterSunday(day.getYear()).plusDays(1)) || day.equals(easterSunday(day.getYear()).minusDays(2));
    }

    static LocalDate easterSunday(int year) {
        int a = year % 19, b = year / 100, c = year % 100, d = b / 4, e = b % 4;
        int f = (b + 8) / 25, g = (b - f + 1) / 3, h = (19 * a + b - d - g + 15) % 30;
        int i = c / 4, k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7;
        int m = (a + 11 * h + 22 * l) / 451;
        int month = (h + l - 7 * m + 114) / 31, day = (h + l - 7 * m + 114) % 31 + 1;
        return LocalDate.of(year, month, day);
    }
}
