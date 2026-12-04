package ledger.report;

import java.io.BufferedReader;

import ledger.catalog.Catalog;
import ledger.ingest.LineParser;
import ledger.ingest.OrderReader;
import ledger.pricing.PriceRules;

/**
 * The nightly report: reads an order export and renders the ledger of the day.
 */
public final class ReportJob {

    private final Catalog catalog;
    private final boolean audit;
    private final int topSize;

    public ReportJob(Catalog catalog, boolean audit, int topSize) {
        this.catalog = catalog;
        this.audit = audit;
        this.topSize = topSize;
    }

    public static ReportJob standard() {
        return new ReportJob(Catalog.standard(), false, 10);
    }

    public String run(BufferedReader export) {
        OrderReader reader = new OrderReader(new LineParser(';'));
        Aggregator aggregator = new Aggregator(catalog, PriceRules.standard(), new AuditTrail(audit));
        reader.read(export, aggregator::accept);
        return new Renderer(catalog).render(aggregator.totals(), reader.rejected(), topSize);
    }
}
