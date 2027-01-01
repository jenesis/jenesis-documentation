package com.example.quotes;

import com.google.common.collect.HashMultiset;
import com.google.common.collect.LinkedHashMultimap;
import com.google.common.collect.Multiset;
import com.google.common.collect.SetMultimap;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * The quote book of a day: for every instrument the price levels it traded at, in the order they were first quoted,
 * how often it was quoted and the volume at each level.
 */
public final class QuoteBook {

  private final SetMultimap<String, Double> levels = LinkedHashMultimap.create();
  private final Multiset<String> quotes = HashMultiset.create();
  private final Map<String, Long> volume = new HashMap<>();
  private int rejected;

  public static QuoteBook of(BufferedReader export) {
    QuoteBook book = new QuoteBook();
    try {
      for (String line = export.readLine(); line != null; line = export.readLine()) {
        if (line.isBlank() || line.startsWith("#")) {
          continue;
        }
        try {
          book.add(QuoteParser.parse(line));
        } catch (IllegalArgumentException e) {
          book.rejected++;
        }
      }
    } catch (IOException e) {
      throw new UncheckedIOException(e);
    }
    return book;
  }

  void add(Quote quote) {
    levels.put(quote.instrument(), quote.price());
    quotes.add(quote.instrument());
    volume.merge(quote.instrument(), (long) quote.size(), Long::sum);
  }

  public String summary() {
    StringBuilder out = new StringBuilder();
    out.append(String.format(Locale.ROOT, "quotes %d, rejected %d, instruments %d%n", quotes.size(), rejected, quotes.elementSet().size()));
    for (String instrument : new TreeSet<>(quotes.elementSet())) {
      Set<Double> prices = levels.get(instrument);
      double first = prices.iterator().next();
      double last = 0;
      double high = Double.NEGATIVE_INFINITY;
      double low = Double.POSITIVE_INFINITY;
      for (double price : prices) {
        last = price;
        high = Math.max(high, price);
        low = Math.min(low, price);
      }
      out.append(String.format(Locale.ROOT, "%-8s %7d quotes %5d levels first %9.6f last %9.6f range %9.6f-%9.6f volume %d%n",
          instrument, quotes.count(instrument), prices.size(), first, last, low, high, volume.get(instrument)));
    }
    return out.toString();
  }
}
