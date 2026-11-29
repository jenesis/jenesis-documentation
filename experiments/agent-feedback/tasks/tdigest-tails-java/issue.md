# t-digest: ranks above 1, quantiles above the maximum and quantiles that decrease

Component: the t-digest quantile sketch of 64-bit floating-point values, its rank and quantile estimates.

## Observed

A digest built only by updating it with values keeps a weight of one in its outermost centroids. A digest read
from a serialized image - the library's own or the reference implementation's - can have outermost centroids of
greater weight, and then three estimates go wrong. Take a digest (compression 100) deserialized from an image with
minimum 0, maximum 100 and the three centroids (mean 10, weight 10), (mean 50, weight 10), (mean 90, weight 10),
total weight 30:

1. **Rank left of the first centroid.** The rank of 5, which lies between the minimum and the first centroid's
   mean, is 3.0. A rank is a fraction of the total weight and must lie between 0 and 1; 0.1 is expected, which
   mirrors the rank of 95 on the right (0.9).
2. **Quantile right of the last centroid.** The quantile at rank 0.9 is 105, above the maximum of 100. 95 is
   expected, which mirrors the quantile at rank 0.1 on the left.
3. **Interpolation between two centroids.** In a digest with minimum -1, maximum 21 and the centroids (0, 4),
   (10, 4), (20, 4), the quantiles at the ranks 2/12, 3/12, 5/12 and 6/12 are 10, 7.5, 2.5 and 20. Between two
   centroids the estimate moves towards the farther centroid, so it falls while the rank grows. 0, 2.5, 7.5 and 10
   are expected. The same shows on a digest built by updating it with the 10,000 values 0 to 9999 (compression
   100): stepping the rank from 0 to 1 in steps of 0.001, most quantiles are smaller than the one before.

## Expected

- Every rank lies between 0 and 1, and the left tail of the rank is the mirror image of the right tail.
- Every quantile lies between the minimum and the maximum, and the right tail of the quantile is the mirror image
  of the left tail.
- Between two centroids the quantile is interpolated towards the nearer centroid, so the quantile never decreases
  as the rank grows.
- Digests whose outermost centroids have a weight of one give the same estimates as before.
