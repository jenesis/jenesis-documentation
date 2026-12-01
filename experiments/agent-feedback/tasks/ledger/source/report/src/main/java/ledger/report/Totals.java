package ledger.report;

import ledger.catalog.Money;

/**
 * What the lines of one SKU add up to.
 */
final class Totals {

    private int lines;
    private long quantity;
    private Money net = Money.ZERO;

    void add(int quantity, Money net) {
        this.lines++;
        this.quantity += quantity;
        this.net = this.net.plus(net);
    }

    int lines() {
        return lines;
    }

    long quantity() {
        return quantity;
    }

    Money net() {
        return net;
    }
}
