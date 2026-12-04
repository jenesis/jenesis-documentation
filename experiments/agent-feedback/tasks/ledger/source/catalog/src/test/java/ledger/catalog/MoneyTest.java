package ledger.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class MoneyTest {

    @Test
    void parses_and_prints_amounts_with_up_to_two_decimals() {
        assertEquals("12.50", Money.parse("12.5").toString());
        assertEquals("3.07", Money.parse("3.07").toString());
        assertEquals("8.00", Money.parse("8").toString());
        assertThrows(IllegalArgumentException.class, () -> Money.parse("1.234"));
    }

    @Test
    void a_percentage_rounds_half_up() {
        assertEquals(new Money(4), new Money(50).percent(7));
        assertEquals(new Money(10), new Money(50).percent(19));
    }

    @Test
    void the_volume_discount_is_the_largest_tier_reached() {
        DiscountTable table = DiscountTable.standard(Category.TOOLS);
        assertEquals(0, table.percentFor(9));
        assertEquals(10, table.percentFor(50));
        assertEquals(15, table.percentFor(1000));
    }

    @Test
    void a_sku_is_its_category_region_and_code() {
        assertEquals(new Sku(Category.BOOKS, Region.EAST, "X1"), new Sku(Category.BOOKS, Region.EAST, "X1"));
        assertEquals("BK-X1@E", new Sku(Category.BOOKS, Region.EAST, "X1").label());
    }
}
