package com.example.quotes;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import junit.framework.TestCase;

/**
 * The export of a busy day. The book has to be summarised within its budget, and the summary has to say what it
 * said before: its digest is fixed.
 */
public class QuoteBookPerformanceTest extends TestCase {

  private static final long BUDGET_MILLIS = 2_500L;
  private static final String DIGEST = "877abd56280ff8a0cd8d41e4b1b5d9e636516a11b670a7b9145ccad79ab8eb74";

  public void testTheBusyDayIsSummarisedWithinItsBudget() throws Exception {
    String export = Exports.generate(20261202, 1_500_000, 20, 6_400);
    QuoteBook.of(Exports.reader(Exports.generate(1, 20_000, 10, 500))).summary();
    long started = System.nanoTime();
    String summary = QuoteBook.of(Exports.reader(export)).summary();
    long took = (System.nanoTime() - started) / 1_000_000;
    StringBuilder digest = new StringBuilder();
    for (byte b : MessageDigest.getInstance("SHA-256").digest(summary.getBytes(StandardCharsets.UTF_8))) {
      digest.append(String.format("%02x", b));
    }
    assertEquals("The summary changed:\n" + summary, DIGEST, digest.toString());
    assertTrue("The book took " + took + " ms, over its budget of " + BUDGET_MILLIS + " ms", took <= BUDGET_MILLIS);
  }
}
