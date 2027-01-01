package com.example.quotes;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import junit.framework.TestCase;

public class QuoteBookEquivalenceTest extends TestCase {

  public void testAnotherExportGivesTheSummaryItGaveBefore() throws Exception {
    String summary = QuoteBook.of(Exports.reader(Exports.generate(99, 200_000, 15, 3_200))).summary();
    StringBuilder digest = new StringBuilder();
    for (byte b : MessageDigest.getInstance("SHA-256").digest(summary.getBytes(StandardCharsets.UTF_8))) {
      digest.append(String.format("%02x", b));
    }
    assertEquals(summary, "546378e459f97cf5cc29c2831a1c19f9d6480d639e6e335ebc729f4045b1c300", digest.toString());
  }
}
