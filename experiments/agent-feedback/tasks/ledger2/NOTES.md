# ledger2

The `ledger` project (see `../ledger/NOTES.md`) with a fourth module, `pricing`: 8,008 price rules
(`rules.txt`, main resources), each for a category, a region, a sales channel and a window of one or two days; the
rule of the highest priority that matches a line adjusts its net. `ReportPerformanceTest` renders the report of a
200,000-line export within 4.5 s and with a fixed SHA-256 digest.

Two causes, neither visible in the code:

1. `PriceRules.resolve` keeps what it resolved in a `HashMap<RuleKey, PriceRule>`, and its javadoc says so, but
   `RuleKey` is a record holding the line's `String[] channels`. A record compares an array component by identity, so
   no lookup ever hits: every line scans the rules (most of 8,000 before a match), and the map grows by one entry per
   line. A profile shows `PriceRule.matches` and `PriceRules.scan` on top.
2. The hash collision of `ledger`: `Sku.hashCode` is `Objects.hash(category, region, code)`, and the 15,000 article
   codes share one `String.hashCode`. Once the scan is gone, `HashMap$TreeNode.find` is on top.

On the machine of the experiment: about 25 s as given, about 17 s with the hash fixed alone, about 7.5-7.9 s with the
cache fixed alone, and about 2.8-3.0 s with both (`reference.patch`: a `List` in the key, `Sku` comparable). The
budget of 4.5 s needs both; the profile shows the second only after the first is fixed.

Decoys: the regular expression compiled per field, the nested loop in `DiscountTable`, Easter computed per line,
`NumberFormat` built per call in `CurrencyFormat` (one call per report), the lock in `ChannelFees` (five calls),
`String.format` in `Renderer`, `AuditTrail` (switched off).

Hidden tests: the performance test, its generator and article codes as given, and a 50,000-line export of another
seed with its digest fixed.
