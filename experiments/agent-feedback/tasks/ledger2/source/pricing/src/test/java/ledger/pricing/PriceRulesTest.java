package ledger.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;

import ledger.catalog.Category;
import ledger.catalog.Region;

class PriceRulesTest {

    @Test
    void the_matching_rule_of_the_highest_priority_applies() {
        PriceRule broad = new PriceRule(1, null, null, null, LocalDate.of(2026, 1, 1), LocalDate.of(2026, 12, 31), -2);
        PriceRule app = new PriceRule(5, Category.GAMES, null, "app", LocalDate.of(2026, 3, 1), LocalDate.of(2026, 3, 7), -10);
        PriceRules rules = new PriceRules(List.of(broad, app));
        assertSame(app, rules.resolve(Category.GAMES, Region.EAST, LocalDate.of(2026, 3, 3), new String[] {"web", "app"}));
        assertSame(broad, rules.resolve(Category.GAMES, Region.EAST, LocalDate.of(2026, 3, 9), new String[] {"app"}));
        assertSame(broad, rules.resolve(Category.BOOKS, Region.EAST, LocalDate.of(2026, 3, 3), new String[] {"app"}));
    }

    @Test
    void no_matching_rule_adjusts_nothing() {
        PriceRules rules = new PriceRules(List.of());
        assertEquals(0, rules.resolve(Category.FOOD, Region.WEST, LocalDate.of(2026, 3, 3), new String[] {"web"}).percent());
    }

    @Test
    void the_shop_has_its_standard_rules() {
        assertEquals(8008, PriceRules.standard().size());
    }
}
