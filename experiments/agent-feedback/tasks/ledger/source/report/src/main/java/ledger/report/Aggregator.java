package ledger.report;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

import ledger.catalog.Catalog;
import ledger.catalog.Money;
import ledger.catalog.Sku;
import ledger.ingest.OrderLine;

/**
 * Adds every order line to the totals of its SKU, net of the category's volume discount.
 */
final class Aggregator {

    private final Catalog catalog;
    private final Map<Sku, Totals> totals = new HashMap<>();
    private final AuditTrail trail;

    Aggregator(Catalog catalog, AuditTrail trail) {
        this.catalog = catalog;
        this.trail = trail;
    }

    void accept(OrderLine line) {
        int discount = catalog.discountPercent(line.sku().category(), line.quantity());
        Money net = line.net();
        Money discounted = new Money(net.cents() - net.percent(discount).cents());
        totals.computeIfAbsent(line.sku(), _ -> new Totals()).add(line.quantity(), discounted);
        trail.record(() -> "booked " + line.quantity() + " x " + line.sku().label() + " at " + discounted);
    }

    Map<Sku, Totals> totals() {
        return Collections.unmodifiableMap(totals);
    }
}
