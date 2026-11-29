# Decoding: the allocation limit for elements that take no input bytes holds per collection, not per value

Component: the binary decoder of generic data (reading one datum against a writer schema).

## Background

An array or map whose items take no bytes in the encoded input - items of type `null`, an empty record, a
zero-length `fixed` - lets a few input bytes declare millions of items. The decoder therefore has a limit, which
the library lets a user configure, on how much it allocates for such items; a block that declares more is rejected
with the library's allocation-limit error instead of being materialized.

## Observed

The limit is checked against each collection on its own. A datum made of several such collections, each under the
limit but together far above it, is decoded in full, and holds a multiple of the limit in memory from an input of a
few dozen bytes. Since a data file carries its own schema, the author of the data chooses that shape. Two examples,
with N chosen so that one collection of N items is under the limit and two of them are over it:

- A record with two fields of type `array<null>`, each holding N items in one block: decoded without an error,
  holding 2N items.
- An `array<array<null>>` whose outer array holds two inner arrays of N items each: decoded without an error,
  holding 2N items. With K inner arrays it holds K times the limit.

## Expected

- The limit applies to everything allocated for such items while decoding one datum, however the collections are
  arranged (side by side in a record, nested in each other, or both): the examples above are rejected with the
  allocation-limit error.
- A datum whose collections together stay under the limit is decoded as before, and the next datum read with the
  same reader starts with the full limit again.
- Collections whose items take input bytes are bounded as before.
