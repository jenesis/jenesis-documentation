package com.example.quotes;

import java.io.BufferedReader;
import java.io.StringReader;
import java.util.Random;

/** Generates a day's export of the desk, the same for the same seed. */
final class Exports {

  private Exports() {}

  static String generate(long seed, int lines, int instruments, int levels) {
    Random random = new Random(seed);
    StringBuilder out = new StringBuilder(lines * 24);
    out.append("# instrument,price,size\n");
    for (int index = 0; index < lines; index++) {
      int instrument = random.nextInt(instruments);
      int tick = random.nextInt(levels);
      double price = 50 + tick / 64.0;
      int size = 1 + random.nextInt(random.nextInt(8) == 0 ? 5000 : 250);
      out.append("BD").append(1000 + instrument).append(',').append(price).append(',').append(size).append('\n');
      if (random.nextInt(1000) == 0) {
        out.append("BD").append(1000 + instrument).append(',').append(price + 0.001).append(",1\n");
      }
    }
    return out.toString();
  }

  static BufferedReader reader(String export) {
    return new BufferedReader(new StringReader(export));
  }
}
