package ledger.ingest;

import java.time.LocalDate;

import ledger.catalog.Money;
import ledger.catalog.Sku;

public record OrderLine(LocalDate date, Sku sku, int quantity, Money unitPrice) {

    public Money net() {
        return unitPrice.times(quantity);
    }
}
