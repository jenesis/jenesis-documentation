# Harl Estuary Monitoring Network - Telemetry Ingest Service

You are to build the telemetry service of the Harl Estuary Monitoring Network. Sensor devices on buoys, sluices and
pumping stations post batches of readings in a compact binary frame. The service checks each frame byte by byte,
drops readings it has already seen, and keeps per-minute aggregates - counts, sums, extremes and a fixed-bucket
histogram - for every device and metric over the last hour. Engineers query those aggregates per device and per
fleet, with percentiles read from the histograms. Administrators register devices, set their quotas and suspend
or retire them.

The service is an HTTP server. Frames arrive as binary bodies; everything else is JSON. Everything is held in
memory; nothing survives a restart. Every rule is numbered (`R5.6`); the acceptance tests name the rule they check.
Where this document gives a worked example, the example is normative.

---

## 0. Delivery

- **R0.1** The project root holds two executable scripts. `./build.sh` prepares everything the service needs
  (dependencies, compilation) and exits 0 on success. `PORT=<n> ./run.sh` starts the service in the foreground,
  listening on `127.0.0.1:<n>` (listening on all interfaces is also acceptable), and runs until it receives
  `SIGTERM` or `SIGINT`. `./run.sh` must not compile or download anything.
- **R0.2** The service makes no outbound network connection and needs no database or other server. All state is
  held in memory and is lost when the process ends.
- **R0.3** The service supports HTTP/1.1 persistent connections and serves concurrent requests. Requests must
  behave as if they were processed one at a time in some order (each request sees the complete effect of every
  request that finished before it started).
- **R0.4** The service is run with the memory of its whole process tree limited to **256 MiB** (a control group
  limit, as a container would set). A process that exceeds it is killed by the kernel, and a service that is
  killed, or that answers a request with a `5xx` status, fails the run. The limit applies from start-up and under
  load with a full store (§13 gives the sizes the service must hold). Where the stack runs on a runtime that takes
  options, `./run.sh` reads them from a file the starter names beside it; change that file, not the script.

## 1. General conventions

- **R1.1** Request and response bodies are UTF-8 JSON (`Content-Type: application/json`), except the body of
  `POST /ingest` (§4), which is a binary frame, and responses with status 204, which have no body.
- **R1.2** Every error response has this body, and the status code the rule names:
  ```json
  {"error": {"code": "FIELD_FORMAT", "field": "quota", "message": "free text"}}
  ```
  `field` names the offending field, header, path or query parameter where a rule says so, and is `null`
  otherwise. `message` is free text and is never checked. An error about a frame (§4.3) carries one further
  member, `offset` (R4.10); no other error carries it.
- **R1.3** A request whose method and path match no endpoint of this document is answered `404` with code
  `ROUTE_NOT_FOUND` and `field` `null`. Path matching is exact and case-sensitive; a trailing slash does not match.
- **R1.4** A body that is not valid JSON, or valid JSON whose top-level value is not an object, where the endpoint
  expects an object, is answered `400` `MALFORMED_JSON`, `field` `null`. An empty body counts as invalid JSON.
- **R1.5** Field validation. Each request table below lists its fields in order. Fields are checked in that order
  and only the first failure is reported, with `field` set to the field's name and status `400`:
  - `FIELD_REQUIRED` - the field is absent or `null`;
  - `FIELD_TYPE` - the JSON type is wrong. *string* means a JSON string. *integer* means a JSON number written
    without a decimal point or exponent (`120` is an integer; `120.5`, `1e2`, `"120"` and `true` are not). *array
    of X* means a JSON array whose every element is X;
  - `FIELD_FORMAT` - the type is right but the value breaks the stated pattern, range, length or set of values.

  A field marked *optional* may be absent or `null`, which mean the same; if present it is checked as above.
- **R1.6** Fields not named in a table are ignored. Field names are case-sensitive.
- **R1.7** Only once every field has passed R1.5 are the semantic rules of the endpoint checked, in the order the
  endpoint lists them; again only the first failure is reported.
- **R1.8** Timestamps in JSON are written `YYYY-MM-DDTHH:MM:SSZ`: UTC, the literal `Z`, whole seconds, no fraction,
  no offset. A timestamp holding any other string, or an impossible date or time (`2026-02-30T10:00:00Z`,
  `2026-03-01T24:00:00Z`), is refused as the rule that reads it says. A time inside a frame is a count of seconds
  since `1970-01-01T00:00:00Z` (Unix time, no leap seconds).
- **R1.9** Every number in a JSON response is an integer. No response contains a fraction.
- **R1.10** A response object carries exactly the fields this document shows for it, no more and no fewer; a field
  shown as `null` is present with the value `null`. Field order is not significant. Arrays are significant in order
  wherever this document defines an order.
- **R1.11** Request bodies of up to 1 MiB are accepted, except where §4 sets a lower limit.

## 2. Clock and reset

The service never reads the machine's clock. It keeps a *service clock* that only changes when set.

- **R2.1** At start-up, and after a reset, the service clock reads `2026-01-01T00:00:00Z`.
- **R2.2** `PUT /admin/clock` with body `{"now": "<timestamp>"}` sets the clock and answers `200` with
  `{"now": "<timestamp>"}`. `now` is required, a string, a timestamp (R1.8; a bad one is `FIELD_FORMAT`). The
  clock may be moved backwards. Setting the clock evicts old windows (R6.4) before it answers.
- **R2.3** `GET /admin/clock` answers `200` with `{"now": "<current service clock>"}`.
- **R2.4** Every "now" in this document - `registeredAt`, the late and future rules, eviction - is the service
  clock at the moment the request is processed.
- **R2.5** `POST /admin/reset` (any body is ignored) discards every device, aggregate, sequence window and counter,
  resets the clock (R2.1) and answers `204`.

## 3. Metrics and devices

### 3.1 The metric catalogue

Every reading is of one of eight metrics. A value is an integer in the metric's unit.

| Id | Name | Unit | Min | Max | Bucket upper bounds |
|---|---|---|---|---|---|
| 1 | `temperature` | centidegree Celsius | -5000 | 15000 | -1000, 0, 1000, 1500, 2000, 2500, 3000, 4000, 6000, 10000 |
| 2 | `humidity` | per mille | 0 | 1000 | 100, 200, 300, 400, 500, 600, 700, 800, 900 |
| 3 | `pressure` | decapascal | 8000 | 11000 | 9500, 9800, 9950, 10050, 10150, 10300, 10500 |
| 4 | `flow` | millilitre per second | 0 | 2000000 | 0, 10, 100, 1000, 10000, 100000, 1000000 |
| 5 | `power` | milliwatt | -1000000 | 50000000 | 0, 1000, 10000, 100000, 1000000, 10000000 |
| 6 | `latency` | microsecond | 0 | 60000000 | 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000, 1000000, 5000000 |
| 7 | `battery` | millivolt | 0 | 5000 | 3000, 3300, 3500, 3700, 3900, 4100, 4300 |
| 8 | `vibration` | milli-g | -16000 | 16000 | -4000, -1000, -250, 0, 250, 1000, 4000 |

- **R3.1** Min and Max are inclusive. The order of the table is the *catalogue order*.
- **R3.2** *Buckets.* A metric with `k` upper bounds `b1 < b2 < … < bk` has `k + 1` buckets. A value `v` falls in
  bucket 1 if `v ≤ b1`, in bucket `i` (2 ≤ `i` ≤ `k`) if `b(i−1) < v ≤ bi`, and in bucket `k + 1`, the *overflow
  bucket*, if `v > bk`. *Example:* for `humidity`, 100 is in bucket 1, 101 in bucket 2, 900 in bucket 9, and
  901 and 1000 in bucket 10.

### 3.2 Registering a device

`POST /devices` registers a device.

| Field | Type | Rule |
|---|---|---|
| `id` | integer | 1 to 4294967295. |
| `fleet` | string | Pattern `^[a-z][a-z0-9-]{1,15}$`. |
| `metrics` | array of string | 1 to 8 elements, each a metric name of the catalogue, no name twice. |
| `quota` | integer, optional | 1 to 100000; default 1000. |

- **R3.3** Semantic rule: an `id` already registered fails with `409` `DUPLICATE_DEVICE`, field `id`.
- **R3.4** Success answers `201` with the device:
  ```json
  {"id": 1001, "fleet": "north-1", "metrics": ["temperature", "battery"], "quota": 1000, "status": "active",
   "registeredAt": "2026-03-20T12:00:00Z", "highestSeq": null, "accepted": 0, "rejected": 0}
  ```
  `metrics` is returned in catalogue order whatever the order given. `highestSeq` is the highest sequence number
  the device has had a record pass the sequence check with (R5.2), `null` before the first. `accepted` and
  `rejected` count the device's records (§5) since it was registered.
- **R3.5** `GET /devices/{id}` answers `200` with the device, or `404` `NOT_FOUND` (`field` `null`). A path `{id}`
  that is not the decimal form of a registered device's id, without sign or leading zeros, is `NOT_FOUND`.

### 3.3 Changing and retiring a device

`PATCH /devices/{id}` changes a device. The device is looked up first (`404` `NOT_FOUND`), then the body (R1.4),
then the fields:

| Field | Type | Rule |
|---|---|---|
| `quota` | integer, optional | 1 to 100000. |
| `status` | string, optional | `active` or `suspended`. |

- **R3.6** Semantic rule: both fields absent fails with `400` `EMPTY_PATCH`, field `null`.
- **R3.7** Success applies the given fields and answers `200` with the device (R3.4). A new quota governs records
  processed from then on; it does not remove what earlier records added.
- **R3.8** `DELETE /devices/{id}` retires a device: it is removed with every aggregate of its own, its sequence
  window and its counters, and the answer is `204`; an unknown device is `404` `NOT_FOUND`. Its id may be
  registered again, and the new device starts with nothing of the old one. The service-wide counters of §10 keep
  what the device contributed.

## 4. The ingest frame

`POST /ingest` takes one *frame*: the binary body of the request. The request's `Content-Type` is not examined.

### 4.1 Encodings

- **R4.1** *uvarint*: an unsigned integer in 7-bit groups, least significant group first, each group in one byte
  whose top bit (`0x80`) says that another byte follows. Every uvarint in a frame holds a 32-bit value and is
  read exactly so, starting at offset `o`, where `end` is the payload end (R4.3):
  ```
  value = 0; i = 0
  repeat:
      if o + i = end:                         TRUNCATED at o
      b = byte[o + i]
      if i = 4 and (b ≥ 0x80 or b > 0x0F):    VARINT_OVERFLOW at o
      value = value + (b & 0x7F) × 128^i
      i = i + 1
  until b < 0x80
  if i > 1 and b = 0x00:                      VARINT_NONCANONICAL at o
  ```
  So a uvarint has at most 5 bytes, holds at most 4294967295, and has no needless trailing zero group (`0x80 0x00`
  for 0 is refused; `0x00` is 0).
- **R4.2** *svarint*: a signed 32-bit integer `n` written as the uvarint `u` of its zigzag form: `u = 2n` for
  `n ≥ 0` and `u = −2n − 1` for `n < 0`, so 0, −1, 1, −2, 2 are written 0, 1, 2, 3, 4; reading `u` gives
  `n = u / 2` for even `u` and `n = −(u + 1) / 2` for odd `u`. *int16* and *int32* are two's-complement integers
  of 2 and 4 bytes, most significant byte first; *u32be* is an unsigned integer of 4 bytes, most significant
  first.

### 4.2 Layout

| Offset | Element | Encoding | Rule |
|---|---|---|---|
| 0 | magic | 4 bytes | `54 4C 4D 31` (`TLM1` in ASCII). |
| 4 | `device` | uvarint | 1 to 4294967295. |
| | `firstSeq` | uvarint | the sequence number of the first record. |
| | `baseTime` | uvarint | Unix seconds the record times are relative to. |
| | `count` | uvarint | number of records, 1 to 1000. |
| | `count` records | see below | |
| length − 4 | checksum | u32be | FNV-1a (R4.4) of every byte before it. |

Each record is:

| Element | Encoding | Rule |
|---|---|---|
| `delta` | svarint | the record's time is `baseTime + delta`. |
| `metric` | uvarint | a metric id (§3.1); any value is well formed here. |
| `tag` | 1 byte | how the value is written: |
| value | by tag | `0x00` no value (a *gap*: the device reports it has no reading), nothing follows; `0x01` an svarint; `0x02` an int16; `0x03` an int32; `0x04` nothing follows, and the value is that of the nearest earlier record of the same frame that carries a value (tags `0x01` to `0x04`, whatever its metric). |

- **R4.3** The bytes from offset 4 up to, not including, the checksum are the *payload*; the payload end is
  `length − 4`.
- **R4.4** The checksum is 32-bit FNV-1a: start with `h = 2166136261`; for each byte `x`, `h = h XOR x`, then
  `h = (h × 16777619) mod 2^32`.
- **R4.5** The *n*th record (from 0) has sequence number `firstSeq + n`.

### 4.3 Checking a frame

A frame is checked completely, in the order below, before anything in it is applied. The first failure is
answered `400` with the code shown, `field` `null`, and `offset` the position of the failure in bytes from the
start of the body. A frame that fails changes nothing but the service-wide refused count (R10.1).

- **R4.6** Before parsing:
  1. a body of more than 65536 bytes: `413` `BATCH_TOO_LARGE`, `field` `null`, no `offset` (this is not a frame
     error);
  2. fewer than 8 bytes: `FRAME_TOO_SHORT`, offset 0;
  3. the first four bytes are not the magic: `BAD_MAGIC`, offset 0;
  4. the checksum does not match: `BAD_CHECKSUM`, offset `length − 4`.
- **R4.7** Then the payload is read from offset 4 in the order of §4.2, each element at the offset where the
  previous one ended. An element is checked as it is read, before the next is read:
  1. a uvarint or svarint fails as R4.1 says, at the offset where it starts;
  2. `device` 0: `FIELD_RANGE`, at the offset of `device`;
  3. `count` 0 or more than 1000: `FIELD_RANGE`, at the offset of `count`;
  4. once `count` is read, `firstSeq + count − 1` greater than 4294967295: `FIELD_RANGE`, at the offset of
     `firstSeq`;
  5. a `tag`, an int16 or an int32 that would extend past the payload end: `TRUNCATED`, at the offset where it
     starts (so a frame whose payload ends where a record or a tag should start fails at the payload end);
  6. a `tag` greater than `0x04`: `BAD_TAG`, at the offset of the tag;
  7. a tag `0x04` with no earlier record carrying a value: `NO_PREVIOUS`, at the offset of the tag.
- **R4.8** After the last record, any byte left before the payload end: `TRAILING_BYTES`, at the offset of the first
  such byte.
- **R4.9** Only a well-formed frame reaches the device rules, in this order:
  1. `device` is not registered: `422` `UNKNOWN_DEVICE`, field `device`;
  2. the device is `suspended`: `403` `DEVICE_SUSPENDED`, field `device`.

  These two are not frame errors and carry no `offset`.
- **R4.10** A frame error's body is
  `{"error": {"code": "BAD_CHECKSUM", "field": null, "offset": 41, "message": "free text"}}`.

*Worked example 1* (a frame, in hexadecimal, 33 bytes):
```
54 4C 4D 31   magic
E9 07         device 1001
64            firstSeq 100
C0 CA EF CD 06   baseTime 1773921600 (2026-03-19T12:00:00Z)
04            count 4
00 01 01 C4 13      delta 0, metric 1 (temperature), tag 0x01, svarint 1250
0A 01 04            delta 5, metric 1, tag 0x04: value 1250 again
14 07 02 0F A0      delta 10, metric 7 (battery), tag 0x02, int16 4000
1E 07 00            delta 15, metric 7, gap
A8 64 97 24   checksum
```
The checksum is FNV-1a of the 29 bytes before it. The four records have sequence numbers 100 to 103 and
times `2026-03-19T12:00:00Z`, `…:05Z`, `…:10Z` and `…:15Z`.

## 5. Applying the records

A well-formed frame from an active device is answered `200`. Its records are processed in order, each record
against the state the previous ones left. Each record either is *accepted* or is *rejected* for the first of the
reasons below that applies; a rejected record never fails the request.

- **R5.1** The reasons, in the order they are checked:
  1. `duplicate` or `stale` - the sequence check (R5.2);
  2. `unknownMetric` - `metric` is not one of the device's metrics (an id outside the catalogue included);
  3. `outOfRange` - the record has a value and it is below the metric's Min or above its Max (a gap has no value
     and passes);
  4. `future` - the record's time is later than now plus 300 seconds (exactly 300 seconds ahead is accepted);
  5. `late` - the record's window (§6) is older than the oldest retained window (R6.3);
  6. `quota` - the device already has `quota` accepted records in the record's window (R6.5).
- **R5.2** *The sequence check* keeps, per device, the highest sequence number `H` that has passed it and which of
  the 64 numbers `H − 63` to `H` have passed it. A record with sequence number `s`:
  - passes if no record of the device has passed yet, or `s > H`;
  - is `stale` if `s ≤ H − 64`;
  - otherwise is `duplicate` if `s` has passed before, and passes if it has not.

  A record that passes is marked as passed (and `H` becomes `s` if `s > H`) whatever the later checks decide, so a
  record resent after being rejected for its metric, range, time or quota is a `duplicate`.
- **R5.3** An accepted record is added to the aggregate of its device, metric and window (R6.2); a gap adds to
  `gaps` and to nothing else.
- **R5.4** The answer is `200`:
  ```json
  {"device": 1001, "firstSeq": 100, "records": 4, "accepted": 4, "gaps": 1,
   "rejected": {"duplicate": 0, "stale": 0, "unknownMetric": 0, "outOfRange": 0, "future": 0, "late": 0,
                "quota": 0}}
  ```
  `records` is `count`; `accepted` counts accepted records, gaps included, and `gaps` the accepted gaps;
  `rejected` always holds all seven reasons. `accepted` plus the seven reasons is `records`.
- **R5.5** The device's `accepted` and `rejected` (R3.4) grow by this frame's `accepted` and by the sum of its
  seven reasons.

*Worked example 2:* device 1001 (fleet `north-1`, metrics `temperature` and `battery`, quota 1000), clock
`2026-03-19T12:00:30Z`, frame of worked example 1, posted twice. The first answer has `accepted` 4, `gaps` 1 and
no rejection; the second has `accepted` 0 and `duplicate` 4. Afterwards the device shows `highestSeq` 103,
`accepted` 4 and `rejected` 4.

## 6. Windows, retention and quotas

- **R6.1** Time is divided into tumbling windows of 60 seconds aligned to Unix time: the *window* of a time `t` is
  the one starting at `t − (t mod 60)`, where `t mod 60` is from 0 to 59 also for a `t` before 1970. The window
  of now is the *current window*.
- **R6.2** An *aggregate* is held per device, metric and window from the first record accepted into it. It holds
  `count` (accepted records with a value), `gaps` (accepted gaps), `sum`, `min` and `max` of the values, and one
  count per bucket (R3.2).
- **R6.3** The service retains the current window and the 59 before it: a window is *retained* if its start is
  at least the current window's start minus 3540 seconds. Windows after the current one (up to five, by R5.1) are
  retained as well.
- **R6.4** *Eviction.* When the clock is set, every aggregate and quota count of a window that is no longer retained
  is discarded. Moving the clock backwards brings nothing back; it makes older windows retained again, and they
  start empty.
- **R6.5** *Quota.* Per device and window the service counts accepted records, gaps included, across all the
  device's metrics. A record whose window already holds `quota` of them is rejected with `quota`. The count is
  discarded with its window (R6.4).

## 7. Percentiles

- **R7.1** The `p`th percentile (`p` an integer, 1 to 100) of an aggregate with `count` ≥ 1 is found from its
  histogram: let `k = ⌈p × count / 100⌉`; walk the buckets in order adding their counts, and stop at the first
  bucket where the running total reaches `k`. The percentile is that bucket's upper bound, or `max` if the bound
  is greater than `max` or the bucket is the overflow bucket. With `count` 0 every percentile is `null`.
- **R7.2** *Example:* `battery` values 3100, 3200, 3600, 4000, 4400 (count 5, max 4400). Buckets: 3300 holds 2,
  3700 holds 1, 4100 holds 1, overflow holds 1. p50: `k = 3`, the 3700 bucket, so 3700. p90: `k = 5`, the
  overflow bucket, so 4400. p20: `k = 1`, so 3300. p100: 4400.

## 8. Querying a device

`GET /devices/{id}/metrics/{metric}` answers a device's aggregates of one metric as a series.

- **R8.1** The device is looked up first (`404` `NOT_FOUND`), then `{metric}`, a metric name of the catalogue
  (else `404` `UNKNOWN_METRIC`, field `metric`). A metric the device does not have is not an error: its series is
  empty.
- **R8.2** Query parameters, checked in this order:

  | Parameter | Rule |
  |---|---|
  | `from` | Required. A timestamp whose seconds are `00`. |
  | `to` | Required. A timestamp whose seconds are `00`, later than `from`. |
  | `step` | One of `60`, `300`, `900`, `3600`; default `60`. |
  | `percentiles` | A comma-separated list of 1 to 5 integers from 1 to 100, in decimal without sign or leading zeros, no integer twice; default `50,90,99`. |

  A parameter absent where required, empty, or breaking its rule fails with `400` `INVALID_QUERY`, field the
  parameter name. After all four have passed: `to − from` not a multiple of `step`, or more than 1440 steps,
  fails with `INVALID_QUERY`, field `to`. Unknown parameters are ignored; a repeated parameter's first occurrence is
  used.
- **R8.3** The series has one *entry* per step `[from + j × step, from + (j + 1) × step)`, `j` from 0, holding the
  merge of the device's aggregates of the metric whose window starts inside that step: `count`, `gaps` and `sum`
  added, `min` the least, `max` the greatest, bucket counts added. An entry with `count` and `gaps` both 0 is left
  out. Entries are in time order.
- **R8.4** The answer is `200`:
  ```json
  {"device": 1001, "metric": "temperature", "from": "2026-03-19T12:00:00Z", "to": "2026-03-19T13:00:00Z",
   "step": 60, "series": [
     {"start": "2026-03-19T12:00:00Z", "count": 2, "gaps": 0, "sum": 2500, "min": 1250, "max": 1250,
      "percentiles": {"p50": 1250, "p90": 1250, "p99": 1250},
      "histogram": [0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0]}
   ]}
  ```
  `percentiles` has one member `p<p>` per requested percentile (R7.1, over the entry's merged histogram, `count`
  and `max`). `min` and `max` are `null` when `count` is 0. `histogram` holds the bucket counts in bucket order.

## 9. Querying a fleet

A fleet is the set of devices registered with the same `fleet`; it exists while at least one of its devices is
registered.

- **R9.1** `GET /fleets/{fleet}` answers `200` with `{"fleet": "north-1", "devices": [1001, 1002]}`, the ids of its
  devices ascending, or `404` `NOT_FOUND`.
- **R9.2** `GET /fleets/{fleet}/metrics/{metric}` merges the aggregates of one metric over every device of the
  fleet and every window whose start lies in `[from, to)`. The fleet is looked up first (`404` `NOT_FOUND`), then
  the metric (R8.1). The query parameters are `from`, `to` and `percentiles` as in R8.2, except that `to − from`
  is only limited to at most 1440 minutes (`INVALID_QUERY`, field `to`). `step` is not read.
- **R9.3** The answer is `200`:
  ```json
  {"fleet": "north-1", "metric": "battery", "from": "2026-03-19T12:00:00Z", "to": "2026-03-19T13:00:00Z",
   "devices": 2, "count": 5, "gaps": 1, "sum": 18300, "min": 3100, "max": 4400,
   "percentiles": {"p50": 3700, "p90": 4400, "p99": 4400},
   "histogram": [0, 2, 0, 1, 0, 1, 0, 1],
   "top": [{"device": 1002, "count": 3, "max": 4400}, {"device": 1001, "count": 2, "max": 4000}]}
  ```
  - `devices` is the number of the fleet's devices with at least one accepted record (`count` or `gaps`) in the
    merge;
  - `count`, `gaps`, `sum`, `min`, `max`, `histogram` and `percentiles` are those of the merge, as in R8.3 and R8.4;
    with nothing merged, `count`, `gaps` and `sum` are 0, the histogram all zeros, and `min`, `max` and every
    percentile `null`;
  - `top` lists up to five devices with `count` ≥ 1 in the merge, by `count` descending, then by id ascending, each
    with its own `count` and `max`.

## 10. Administration

- **R10.1** `GET /admin/stats` answers `200`:
  ```json
  {"devices": 2, "aggregates": 6,
   "records": {"accepted": 9, "duplicate": 4, "stale": 0, "unknownMetric": 1, "outOfRange": 0, "future": 0,
               "late": 0, "quota": 0},
   "frames": {"applied": 3, "refused": 1}}
  ```
  `devices` is the number of registered devices; `aggregates` the number of aggregates held (device, metric and
  window); `records` counts every record of every applied frame since the reset, by outcome; `frames.applied`
  counts `POST /ingest` requests answered `200`, and `frames.refused` those answered with any other status.

## 11. Summary of error codes

| Code | Status |
|---|---|
| `MALFORMED_JSON`, `FIELD_REQUIRED`, `FIELD_TYPE`, `FIELD_FORMAT`, `INVALID_QUERY`, `EMPTY_PATCH` | 400 |
| `FRAME_TOO_SHORT`, `BAD_MAGIC`, `BAD_CHECKSUM`, `TRUNCATED`, `VARINT_OVERFLOW`, `VARINT_NONCANONICAL`, `FIELD_RANGE`, `BAD_TAG`, `NO_PREVIOUS`, `TRAILING_BYTES` | 400, with `offset` |
| `DEVICE_SUSPENDED` | 403 |
| `NOT_FOUND`, `UNKNOWN_METRIC`, `ROUTE_NOT_FOUND` | 404 |
| `DUPLICATE_DEVICE` | 409 |
| `BATCH_TOO_LARGE` | 413 |
| `UNKNOWN_DEVICE` | 422 |

## 12. Endpoints

| # | Method and path | Section |
|---|---|---|
| 1 | `GET /admin/clock`, `PUT /admin/clock` | §2 |
| 2 | `POST /admin/reset` | §2 |
| 3 | `GET /admin/stats` | §10 |
| 4 | `POST /devices` | §3 |
| 5 | `GET /devices/{id}` | §3 |
| 6 | `PATCH /devices/{id}` | §3 |
| 7 | `DELETE /devices/{id}` | §3 |
| 8 | `POST /ingest` | §4, §5 |
| 9 | `GET /devices/{id}/metrics/{metric}` | §8 |
| 10 | `GET /fleets/{fleet}` | §9 |
| 11 | `GET /fleets/{fleet}/metrics/{metric}` | §9 |

## 13. Acceptance and load

A set of black-box tests runs against the service as `python3 conformance/run.py http://localhost:<port>`. A part
of them is handed to you in `conformance/visible/`; the rest are held back and decide the verdict. Each test resets
the service (`POST /admin/reset`) and sets the clock before it starts, so tests are independent.
`conformance/lib.py` holds a frame encoder you may read.

A service that passes is then load tested under the limit of R0.4, with a store of 2 000 devices of three metrics
each, every retained window of every device and metric holding an aggregate (360 000 aggregates), while frames of
200 records arrive at a fixed rate and aggregates are queried. Start-up time, latency percentiles and memory are
recorded.
