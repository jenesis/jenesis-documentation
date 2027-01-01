package ledger.ingest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;

import org.junit.jupiter.api.Test;

import ledger.catalog.Category;
import ledger.catalog.Money;
import ledger.catalog.Region;
import ledger.catalog.Sku;

class LineParserTest {

    private final LineParser parser = new LineParser(';');

    @Test
    void reads_a_padded_line() {
        OrderLine line = parser.parse("2026-03-03; north \t;GA; AB12C ;4\t;19.99;web|app");
        assertEquals(new Sku(Category.GAMES, Region.NORTH, "AB12C"), line.sku());
        assertEquals(4, line.quantity());
        assertEquals(Money.parse("19.99"), line.unitPrice());
    }

    @Test
    void books_an_order_of_a_holiday_on_the_next_working_day() {
        assertEquals(LocalDate.of(2026, 12, 28), parser.parse("2026-12-25;south;BK;X12;1;1.00;store").date());
        assertEquals(LocalDate.of(2026, 4, 7), parser.parse("2026-04-06;south;BK;X12;1;1.00;store").date());
    }

    @Test
    void refuses_a_line_without_six_fields() {
        assertThrows(IllegalArgumentException.class, () -> parser.parse("2026-03-03;north;GA;AB12C;4;1.00"));
    }
}
