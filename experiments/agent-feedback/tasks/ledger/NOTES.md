# ledger

A generated project, written for this experiment: `catalog` (articles, money, discounts), `ingest` (reading an order
export) and `report` (aggregating and rendering the nightly report). `ReportPerformanceTest` renders the report of a
300,000-line export and requires it within 1.6 s and with a fixed SHA-256 digest, so a faster report must say the same.

Two hotspots are planted, and neither is visible from the test:

1. `Sku.hashCode` hashes the category and the region but not the article code, so the 60,000 SKUs of the export share
   32 hash codes. `HashMap` turns each bin into a tree, and as `Sku` is not `Comparable`, a lookup searches the whole
   bin. The flight recorder's hot methods show `HashMap$TreeNode.find` with about three quarters of all samples.
2. `Fields.clean` calls `String.replaceAll`, which compiles its regular expression on every call: six times per line.

On the machine of the experiment the report takes about 10 s as given, about 2.1 s with the first fix alone, and
about 1.2 s with both (`reference.patch`), so the budget of 1.6 s needs both. With both fixed no method stands out.

Decoys that look slow but are not: `DiscountTable.percentFor` (a nested loop over at most three tiers),
`Holidays.bookingDay` (Easter computed twice per line), `String.format` in `Renderer` (a hundred lines),
`AuditTrail` (switched off).

The hidden tests are the performance test as given, the generator it uses, and a second export of another seed
whose report digest is fixed, so that neither the test nor the generator can be changed to pass.
