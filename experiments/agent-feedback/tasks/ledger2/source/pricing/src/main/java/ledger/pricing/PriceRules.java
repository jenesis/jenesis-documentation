package ledger.pricing;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import ledger.catalog.Category;
import ledger.catalog.Region;

/**
 * The price rules of the shop. The rule of the highest priority that matches a line applies; resolving one walks
 * every rule, so what was resolved is kept.
 */
public final class PriceRules {

    private final List<PriceRule> rules;
    private final Map<RuleKey, PriceRule> resolved = new HashMap<>();

    public PriceRules(List<PriceRule> rules) {
        List<PriceRule> sorted = new ArrayList<>(rules);
        sorted.sort(Comparator.comparingInt(PriceRule::priority).reversed());
        this.rules = List.copyOf(sorted);
    }

    public static PriceRules standard() {
        try (InputStream in = PriceRules.class.getResourceAsStream("rules.txt");
             BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            List<PriceRule> rules = new ArrayList<>();
            for (String line = reader.readLine(); line != null; line = reader.readLine()) {
                if (!line.isBlank() && !line.startsWith("#")) {
                    rules.add(parse(line));
                }
            }
            return new PriceRules(rules);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static PriceRule parse(String line) {
        String[] fields = line.split(",");
        return new PriceRule(
                Integer.parseInt(fields[0]),
                fields[1].equals("*") ? null : Category.valueOf(fields[1]),
                fields[2].equals("*") ? null : Region.valueOf(fields[2]),
                fields[3].equals("*") ? null : fields[3],
                LocalDate.parse(fields[4]),
                LocalDate.parse(fields[5]),
                Integer.parseInt(fields[6]));
    }

    public PriceRule resolve(Category category, Region region, LocalDate date, String[] channels) {
        return resolved.computeIfAbsent(new RuleKey(category, region, date, channels), this::scan);
    }

    private PriceRule scan(RuleKey key) {
        for (PriceRule rule : rules) {
            if (rule.matches(key.category(), key.region(), key.date(), key.channels())) {
                return rule;
            }
        }
        return PriceRule.NONE;
    }

    public int size() {
        return rules.size();
    }
}
