# A t-digest fed with values of very large magnitude returns quantiles that are not numbers

Component: the t-digest quantile sketch of 64-bit floating-point values.

## Observed

Every input value is finite, yet the sketch's estimates are not. Create an empty t-digest with the default
compression and update it 10,000 times, alternating the largest finite 64-bit floating-point value
(`1.7976931348623157E308`) and its negation (`-1.7976931348623157E308`).

- The total weight is 10,000, as it should be.
- The quantiles at the ranks 0.25, 0.5 and 0.75 are not finite: they come out as minus infinity, NaN and plus
  infinity.
- The sketch's state is no longer sound once the buffered values have been merged into centroids: the centroid
  means, and with them the minimum and maximum the sketch reports, can stop being finite numbers.

The same happens with any mix of values close to both ends of the floating-point range; values of ordinary magnitude are
not affected.

## Expected

- A sketch that has only been given finite values keeps finite centroid means, reports the smallest and the largest
  value it was given as its minimum and maximum, and every quantile it returns is finite and lies between the two.
- Such a sketch can still be serialized and deserialized, and the copy has the same total weight, minimum and
  maximum.
- Sketches of values of ordinary magnitude give the same estimates as before.
