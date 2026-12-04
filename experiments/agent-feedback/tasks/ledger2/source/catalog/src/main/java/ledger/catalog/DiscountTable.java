package ledger.catalog;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * The volume discounts of a category: the largest tier whose threshold a quantity reaches applies.
 */
public final class DiscountTable {

    public record Tier(int threshold, int percent) {
    }

    private final List<Tier> tiers;

    public DiscountTable(List<Tier> tiers) {
        List<Tier> sorted = new ArrayList<>(tiers);
        sorted.sort(Comparator.comparingInt(Tier::threshold));
        this.tiers = List.copyOf(sorted);
    }

    public static DiscountTable standard(Category category) {
        return switch (category) {
            case BOOKS, FOOD -> new DiscountTable(List.of());
            case TOOLS, GARDEN -> new DiscountTable(List.of(new Tier(10, 5), new Tier(50, 10), new Tier(200, 15)));
            default -> new DiscountTable(List.of(new Tier(20, 3), new Tier(100, 6)));
        };
    }

    public int percentFor(int quantity) {
        int percent = 0;
        for (Tier tier : tiers) {
            for (int step = 0; step < tiers.size(); step++) {
                if (tiers.get(step) == tier && quantity >= tier.threshold()) {
                    percent = tier.percent();
                }
            }
        }
        return percent;
    }
}
