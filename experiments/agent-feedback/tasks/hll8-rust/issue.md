# An HLL_8 sketch image with a register value above 63 is accepted without an error

Component: the HyperLogLog (HLL) sketch, type HLL_8 (one byte per register), reading a serialized image.

## Observed

In an HLL_8 sketch each register holds a rank, which is always in the range 0 to 63. A serialized image whose
register bytes hold a larger value is nevertheless accepted when it is read.

Build an HLL_8 sketch that is in HLL mode (for example lgK 10 and 10,000 distinct values), serialize it as an
updatable image, set the last byte of the image - the last register - to 64, and read the image back. No error is
raised, and the sketch is used as if the image were valid, although no register can hold a rank above 63: the
image is corrupt.

## Expected

- An HLL_8 image with any register value above 63 is rejected as invalid (corrupt) data, with the error the
  library raises for other invalid images; the message names the HLL8 slot and the value found.
- This holds for every way the library reads such an image: deserializing it into a sketch or into a union, and
  wrapping it in place, read-only or writable, where the library offers that.
- Valid images, of every HLL type and mode, are read as before.
