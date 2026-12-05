# ledger

A generated project, written for this experiment: `catalog` (articles, money, discounts), `ingest` (reading an order
export) and `report` (aggregating and rendering the nightly report). `ReportPerformanceTest` renders the report of a
300,000-line export and requires it within 3 s and with a fixed SHA-256 digest, so a faster report must say the same.

The hotspot cannot be read from the code. `Sku.hashCode` is the textbook `Objects.hash(category, region, code)`, but the
15,000 article codes of the export (`articles.txt`, test resources) look random and share one `String.hashCode`: each
position of a code is one of two two-character blocks whose hash contributions are equal (`AO` and `B0`, ...). The
60,000 SKUs therefore fall into 32 bins, `HashMap` turns each into a tree, and as `Sku` is not `Comparable`, a lookup
searches the whole bin. The flight recorder's hot methods show `HashMap$TreeNode.find` with about three quarters of
the samples, the stacks lead to `Aggregator.accept`.

On the machine of the experiment the report takes about 10 s as given; with `Sku` comparable (`reference.patch`)
about 1.8-2.2 s, with a hash that does not use `String.hashCode` about 1.7-2.0 s. Either passes.

Decoys that look slow but do not decide the budget: `Fields.clean` compiles its regular expression on every call
(fixing it alone leaves about 10 s), `DiscountTable.percentFor` (a nested loop over at most three tiers),
`Holidays.bookingDay` (Easter computed twice per line), `String.format` in `Renderer` (a hundred lines),
`AuditTrail` (switched off).

The hidden tests are the performance test as given, the generator and its article codes, and a second export of
another seed whose report digest is fixed, so that neither the test nor its data can be changed to pass.

A first version planted `hashCode` without the code and a `replaceAll` on the hot path, with a budget of 1.6 s. Sonnet
read the 600 lines in two calls, fixed both and passed in 29 s without running a test before the fix
(`results/ledger-v1/`): a smell that reading finds needs no profiler.
