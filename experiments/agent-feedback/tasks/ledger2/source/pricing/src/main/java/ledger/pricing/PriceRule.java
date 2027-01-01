package ledger.pricing;

import java.time.LocalDate;

import ledger.catalog.Category;
import ledger.catalog.Region;

/**
 * A price adjustment: in percent of the net, for a category, a region and a sales channel within a period. A
 * {@code null} category, region or channel matches every one.
 */
public record PriceRule(int priority, Category category, Region region, String channel, LocalDate from, LocalDate to,
                        int percent) {

    public static final PriceRule NONE = new PriceRule(Integer.MIN_VALUE, null, null, null, LocalDate.MIN, LocalDate.MAX, 0);

    boolean matches(Category category, Region region, LocalDate date, String[] channels) {
        if (date.isBefore(from) || date.isAfter(to)) {
            return false;
        }
        if (channel != null && !contains(channels, channel)) {
            return false;
        }
        return (this.category == null || this.category == category) && (this.region == null || this.region == region);
    }

    private static boolean contains(String[] channels, String channel) {
        for (String candidate : channels) {
            if (channel.equals(candidate)) {
                return true;
            }
        }
        return false;
    }
}
