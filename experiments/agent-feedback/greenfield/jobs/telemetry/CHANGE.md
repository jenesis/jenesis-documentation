# Change request 1 - A day of history in ten-minute rollups

The engineers want to look back further than an hour. The minute windows stay as they are, but a window that falls
out of the hour is no longer thrown away: it is folded into a *rollup* of ten minutes, and rollups are kept for a
day. Queries whose steps are long enough to hold a whole rollup read the rollups beside the minute windows, so a
query over the last day answers in ten-minute detail and a query over the last hour still answers minute by minute.

This document adds §14 and §15 to the specification and amends the rules listed in §16. Every rule of the
specification not named in §16 stands unchanged. Rules are numbered as in the specification; where this document
gives a worked example, the example is normative.

---

## 14. Rollups

- **R14.1** A *rollup* is held per device, metric and *block*: a block is a span of 600 seconds aligned to Unix
  time, and the block of a time `t` starts at `t − (t mod 600)`. A rollup holds what an aggregate holds (R6.2):
  `count`, `gaps`, `sum`, `min`, `max` and one count per bucket.
- **R14.2** *Folding.* When a window stops being retained (R6.4), its aggregate is merged into the rollup of the
  same device and metric whose block contains the window's start, creating that rollup if it does not exist yet.
  Merging adds `count`, `gaps`, `sum` and the bucket counts, and takes the lesser `min` and the greater `max`. The
  window's quota count is still discarded, as before.
- **R14.3** *Rollup retention.* The *current block* is the block of now. A rollup is retained if its block starts at or
  after the current block's start minus 85800 seconds: the current block and the 143 before it. When the clock is
  set, windows are folded first and then every rollup that is not retained is discarded; a window whose rollup
  would not be retained is discarded without being folded.
- **R14.4** Moving the clock backwards brings nothing back, as R6.4 says for windows: a rollup that was discarded is
  gone, and a rollup that is held stays held. A window that is retained again after the clock moved back starts
  empty; when it is evicted again, it is folded into the rollup that already holds what was folded before.
- **R14.5** Rollups never receive records directly. A record whose window is not retained is still `late` (R5.1),
  whether or not a rollup holds its block.
- **R14.6** Retiring a device (R3.8) removes its rollups; a reset (R2.5) discards every rollup.
- **R14.7** `GET /admin/stats` (R10.1) is unchanged: its `aggregates` counts windows only.

*Worked example 3:* device 1001, clock `2026-03-19T12:15:00Z`, one frame with `battery` 3100 at `12:03:10`, 3500 at
`12:08:00` and 4200 at `12:10:30`. The clock is then set to `2026-03-19T13:10:30Z`. The current window starts at
`13:10:00`, so the windows `12:03`, `12:08` and `12:10` are no longer retained (the oldest retained one is `12:11`), and the first two fold into the
rollup of block `12:00` and the third into the rollup of block `12:10`. The series of R8.4 from `12:00:00Z` to
`13:00:00Z` with `step=600` has two entries: `12:00:00Z` with `count` 2, `sum` 6600, `min` 3100, `max` 3500, and
`12:10:00Z` with `count` 1, `sum` 4200. With `step=60` the series is empty.

## 15. The retention report

- **R15.1** `GET /admin/retention` answers `200`:
  ```json
  {"aggregates": 120, "rollups": 36, "oldestWindow": "2026-03-19T12:11:00Z",
   "oldestRollup": "2026-03-18T13:20:00Z"}
  ```
  `aggregates` is the number of windows held (as `GET /admin/stats` counts them) and `rollups` the number of
  rollups held, of every device and metric. `oldestWindow` is the start of the oldest window the clock retains
  (R6.3) and `oldestRollup` the start of the oldest block it retains (R14.3), whether or not anything is held there;
  both are read from the clock alone.

## 16. Amended rules

- **R6.4** *(amended)* When the clock is set, every window that is no longer retained is folded into its rollup or
  discarded as R14.2 and R14.3 say, and its quota count is discarded. Moving the clock backwards brings nothing back;
  it makes older windows retained again, and they start empty.
- **R8.2** *(amended)* `step` is one of `60`, `300`, `600`, `900`, `1800`, `3600`; default `60`. Everything else in
  R8.2 stands.
- **R8.3** *(amended)* An entry `[from + j × step, from + (j + 1) × step)` holds the merge of the device's aggregates
  of the metric whose window starts inside it **and of its rollups of the metric whose block lies wholly inside it**
  (the block's start at or after the entry's start, and the block's end at or before the entry's end). A rollup that
  lies partly inside an entry is left out of it. Everything else in R8.3 stands; so with `step` 60 or 300 no rollup
  is ever read.
- **R9.2** *(amended)* The fleet merge holds the aggregates whose window starts in `[from, to)` and the rollups whose
  block lies wholly inside `[from, to)`. Everything else in R9.2 stands.
- **R9.3** *(amended)* A device counts in `devices`, and qualifies for `top`, by what the amended merge holds of it.
- **§12** *(amended)* The endpoints gain `GET /admin/retention` (§15).
