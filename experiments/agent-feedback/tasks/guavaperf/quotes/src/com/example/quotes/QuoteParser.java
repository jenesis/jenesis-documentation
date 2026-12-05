package com.example.quotes;

import com.google.common.base.Splitter;
import java.util.List;

/** Reads a line of the desk's export: {@code instrument,price,size}, a price being a decimal of 64ths. */
public final class QuoteParser {

  private QuoteParser() {}

  public static Quote parse(String line) {
    List<String> fields = Splitter.on(',').trimResults().splitToList(line);
    if (fields.size() != 3) {
      throw new IllegalArgumentException("Expected instrument,price,size but got: " + line);
    }
    double price = Double.parseDouble(fields.get(1));
    if (price * 64 != Math.rint(price * 64)) {
      throw new IllegalArgumentException("A price is quoted in 64ths, not " + fields.get(1));
    }
    int size = Integer.parseInt(fields.get(2));
    if (size <= 0) {
      throw new IllegalArgumentException("A size is positive, not " + size);
    }
    return new Quote(fields.get(0), price, size);
  }
}
