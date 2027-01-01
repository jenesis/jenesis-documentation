package ledger.report;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import ledger.catalog.Category;
import ledger.catalog.Sku;

/**
 * The best-selling SKUs of each category by net revenue, ties broken by code and region so that the order is
 * the same on every run.
 */
final class Ranking {

    private static final Comparator<Map.Entry<Sku, Totals>> ORDER = Comparator
            .comparing((Map.Entry<Sku, Totals> entry) -> entry.getValue().net()).reversed()
            .thenComparing(entry -> entry.getKey().code())
            .thenComparing(entry -> entry.getKey().region());

    private Ranking() {
    }

    static Map<Category, List<Map.Entry<Sku, Totals>>> top(Map<Sku, Totals> totals, int size) {
        Map<Category, List<Map.Entry<Sku, Totals>>> byCategory = new EnumMap<>(Category.class);
        for (Map.Entry<Sku, Totals> entry : totals.entrySet()) {
            byCategory.computeIfAbsent(entry.getKey().category(), _ -> new ArrayList<>()).add(entry);
        }
        Map<Category, List<Map.Entry<Sku, Totals>>> top = new EnumMap<>(Category.class);
        byCategory.forEach((category, entries) -> {
            entries.sort(ORDER);
            top.put(category, List.copyOf(entries.subList(0, Math.min(size, entries.size()))));
        });
        return top;
    }
}
