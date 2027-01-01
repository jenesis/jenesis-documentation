package ledger.report;

import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

import ledger.catalog.Money;

/**
 * Prints an amount the way the finance department reads it.
 */
final class CurrencyFormat {

    private CurrencyFormat() {
    }

    static String euros(Money money) {
        NumberFormat format = NumberFormat.getCurrencyInstance(Locale.GERMANY);
        format.setCurrency(Currency.getInstance("EUR"));
        return format.format(BigDecimal.valueOf(money.cents(), 2));
    }
}
