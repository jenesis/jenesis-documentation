package ledger.catalog;

import java.util.EnumMap;
import java.util.Map;

/**
 * What the shop knows of its categories: their discount tables and their tax.
 */
public final class Catalog {

    private final Map<Category, DiscountTable> discounts;

    public Catalog(Map<Category, DiscountTable> discounts) {
        this.discounts = new EnumMap<>(discounts);
    }

    public static Catalog standard() {
        Map<Category, DiscountTable> discounts = new EnumMap<>(Category.class);
        for (Category category : Category.values()) {
            discounts.put(category, DiscountTable.standard(category));
        }
        return new Catalog(discounts);
    }

    public int discountPercent(Category category, int quantity) {
        DiscountTable table = discounts.get(category);
        return table == null ? 0 : table.percentFor(quantity);
    }

    public Money vat(Category category, Money net) {
        return net.percent(category.vatPercent());
    }
}
