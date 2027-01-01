package ledger.pricing;

import java.time.LocalDate;

import ledger.catalog.Category;
import ledger.catalog.Region;

/**
 * What decides which price rule applies to a line.
 */
record RuleKey(Category category, Region region, LocalDate date, String[] channels) {
}
