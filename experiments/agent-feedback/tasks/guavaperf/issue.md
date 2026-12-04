The end-of-day quote book of the bond desk has become too slow. `QuoteBookPerformanceTest` in the `quotes` module
summarises a busy day's export and fails: the summary takes far longer than its budget of 2.5 seconds.

The `quotes` module is the desk's own code, reviewed and released as it is: leave everything under `quotes/` unchanged
and fix the slowdown where it arises.
