package com.example.quotes;

import junit.framework.TestCase;

public class QuoteBookTest extends TestCase {

  public void testCountsQuotesLevelsAndVolume() {
    String export = "# instrument,price,size\nBD1,100.5,10\nBD1, 100.5 ,5\nBD1,100.515625,1\nBD2,99.0,7\nBD2,99.001,1\n";
    String summary = QuoteBook.of(Exports.reader(export)).summary();
    assertTrue(summary, summary.startsWith("quotes 4, rejected 1, instruments 2\n"));
    assertTrue(summary, summary.contains("BD1            3 quotes     2 levels first 100.500000 last 100.515625"));
    assertTrue(summary, summary.contains("volume 16"));
  }

  public void testTheSameExportGivesTheSameSummary() {
    String export = Exports.generate(5, 5_000, 10, 500);
    assertEquals(QuoteBook.of(Exports.reader(export)).summary(), QuoteBook.of(Exports.reader(export)).summary());
  }
}
