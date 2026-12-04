package ledger.report;

import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import ledger.catalog.Catalog;
import ledger.catalog.Category;
import ledger.catalog.Money;
import ledger.catalog.Region;
import ledger.catalog.Sku;
import ledger.pricing.ChannelFees;

/**
 * Writes the report: a line per category and region with its net revenue and tax, then the best sellers.
 */
final class Renderer {

    private final Catalog catalog;

    Renderer(Catalog catalog) {
        this.catalog = catalog;
    }

    String render(Map<Sku, Totals> totals, int rejected, int topSize) {
        Map<Category, Map<Region, Money>> revenue = new EnumMap<>(Category.class);
        long lines = 0;
        for (Map.Entry<Sku, Totals> entry : totals.entrySet()) {
            Sku sku = entry.getKey();
            revenue.computeIfAbsent(sku.category(), _ -> new EnumMap<>(Region.class))
                    .merge(sku.region(), entry.getValue().net(), Money::plus);
            lines += entry.getValue().lines();
        }
        StringBuilder out = new StringBuilder();
        out.append("LEDGER REPORT\n");
        out.append(String.format(Locale.ROOT, "lines booked: %d, rejected: %d, articles: %d%n", lines, rejected, totals.size()));
        for (Category category : Category.values()) {
            Map<Region, Money> regions = revenue.getOrDefault(category, Map.of());
            for (Region region : Region.values()) {
                Money net = regions.getOrDefault(region, Money.ZERO);
                out.append(String.format(Locale.ROOT, "%-8s %-6s net %14s vat %12s%n",
                        category, region, net, catalog.vat(category, net)));
            }
        }
        Map<Category, List<Map.Entry<Sku, Totals>>> top = Ranking.top(totals, topSize);
        for (Category category : Category.values()) {
            out.append("top ").append(category).append('\n');
            for (Map.Entry<Sku, Totals> entry : top.getOrDefault(category, List.of())) {
                out.append(String.format(Locale.ROOT, "  %-20s %8d units %14s%n",
                        entry.getKey().label(), entry.getValue().quantity(), entry.getValue().net()));
            }
        }
        Money total = Money.ZERO;
        for (Map<Region, Money> regions : revenue.values()) {
            for (Money net : regions.values()) {
                total = total.plus(net);
            }
        }
        out.append("total ").append(CurrencyFormat.euros(total)).append('\n');
        for (String channel : ChannelFees.channels()) {
            out.append(String.format(Locale.ROOT, "fee %-8s %5d bp%n", channel, ChannelFees.basisPoints(channel)));
        }
        return out.toString();
    }
}
