package ledger.report;

import java.io.BufferedReader;
import java.io.StringReader;
import java.time.LocalDate;
import java.util.Random;

import ledger.catalog.Category;
import ledger.catalog.Region;

/**
 * Generates an order export as the shop systems write it, the same for the same seed.
 */
final class Exports {

    private Exports() {
    }

    static String generate(long seed, int lines, int articles) {
        Random random = new Random(seed);
        Category[] categories = Category.values();
        Region[] regions = Region.values();
        StringBuilder out = new StringBuilder(lines * 48);
        out.append("date;region;category;code;quantity;price\n");
        LocalDate start = LocalDate.of(2026, 3, 1);
        for (int index = 0; index < lines; index++) {
            int article = random.nextInt(articles);
            Category category = categories[article % categories.length];
            Region region = regions[random.nextInt(regions.length)];
            String code = "A" + Integer.toString(article * 7919 % 1_000_003, 36).toUpperCase();
            int quantity = 1 + random.nextInt(random.nextInt(10) == 0 ? 300 : 12);
            int cents = 99 + (article * 37 % 25_000);
            String price = cents / 100 + "." + (cents % 100 < 10 ? "0" : "") + cents % 100;
            LocalDate date = start.plusDays(random.nextInt(60));
            boolean padded = random.nextInt(3) == 0;
            String gap = padded ? " \t " : "";
            if (random.nextInt(500) == 0) {
                out.append(date).append(";NOWHERE;").append(category.prefix()).append(';').append(code)
                        .append(";1;1.00\n");
                continue;
            }
            out.append(date).append(';')
                    .append(gap).append(region.name().toLowerCase()).append(gap).append(';')
                    .append(category.prefix()).append(';')
                    .append(gap).append(code).append(';')
                    .append(quantity).append(gap).append(';')
                    .append(price).append('\n');
        }
        return out.toString();
    }

    static BufferedReader reader(String export) {
        return new BufferedReader(new StringReader(export));
    }
}
