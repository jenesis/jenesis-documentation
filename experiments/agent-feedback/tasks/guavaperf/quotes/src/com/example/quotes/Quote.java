package com.example.quotes;

/** A quote of the bond desk: an instrument, a clean price in 64ths of a point and a size in thousands. */
public final class Quote {

  private final String instrument;
  private final double price;
  private final int size;

  public Quote(String instrument, double price, int size) {
    this.instrument = instrument;
    this.price = price;
    this.size = size;
  }

  public String instrument() {
    return instrument;
  }

  public double price() {
    return price;
  }

  public int size() {
    return size;
  }
}
