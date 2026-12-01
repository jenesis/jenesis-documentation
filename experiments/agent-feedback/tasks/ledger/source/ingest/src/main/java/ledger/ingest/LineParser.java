package ledger.ingest;

import java.time.LocalDate;
import java.util.List;
import java.util.regex.Pattern;

import ledger.catalog.Category;
import ledger.catalog.Money;
import ledger.catalog.Region;
import ledger.catalog.Sku;

/**
 * Reads a line of an order export: {@code date;region;category;code;quantity;unit price}.
 */
public final class LineParser {

    private static final Pattern CODE = Pattern.compile("[A-Z0-9]{3,32}");

    private final char separator;

    public LineParser(char separator) {
        this.separator = separator;
    }

    public OrderLine parse(String line) {
        List<String> fields = Fields.split(line, separator);
        if (fields.size() != 6) {
            throw new IllegalArgumentException("Expected 6 fields but found " + fields.size() + " in: " + line);
        }
        String code = fields.get(3);
        if (!CODE.matcher(code).matches()) {
            throw new IllegalArgumentException("Not an article code: " + code);
        }
        Sku sku = new Sku(Category.ofPrefix(fields.get(2)), Region.of(fields.get(1)), code);
        int quantity = Integer.parseInt(fields.get(4));
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive in: " + line);
        }
        return new OrderLine(Holidays.bookingDay(LocalDate.parse(fields.get(0))), sku, quantity, Money.parse(fields.get(5)));
    }
}
