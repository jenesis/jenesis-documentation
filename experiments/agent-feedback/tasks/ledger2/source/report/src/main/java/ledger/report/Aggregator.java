package ledger.report;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

import ledger.catalog.Catalog;
import ledger.catalog.Money;
import ledger.catalog.Sku;
import ledger.ingest.OrderLine;
import ledger.pricing.PriceRule;
import ledger.pricing.PriceRules;

/**
 * Adds every order line to the totals of its SKU, net of the category's volume discount.
 */
final class Aggregator {

    private final Catalog catalog;
    private final PriceRules rules;
    private final Map<Sku, Totals> totals = new HashMap<>();
    private final AuditTrail trail;

    Aggregator(Catalog catalog, PriceRules rules, AuditTrail trail) {
        this.catalog = catalog;
        this.rules = rules;
        this.trail = trail;
    }

    void accept(OrderLine line) {
        int discount = catalog.discountPercent(line.sku().category(), line.quantity());
        Money net = line.net();
        PriceRule rule = rules.resolve(line.sku().category(), line.sku().region(), line.date(), line.channels());
        Money adjusted = net.plus(net.percent(rule.percent()));
        Money discounted = new Money(adjusted.cents() - adjusted.percent(discount).cents());
        totals.computeIfAbsent(line.sku(), _ -> new Totals()).add(line.quantity(), discounted);
        trail.record(() -> "booked " + line.quantity() + " x " + line.sku().label() + " at " + discounted);
    }

    Map<Sku, Totals> totals() {
        return Collections.unmodifiableMap(totals);
    }
}
