# Change request 1 - Tariff schedules

The Navigation now revises its tariff during the year. A *tariff schedule* takes effect from a stated instant and
changes three things: a factor on every lock fee, the minimum toll, and the share of the toll a delay rebate may
reach. A toll is priced under the schedule in force when the vessel *entered* the first lock, not when the passage
is declared, so a passage declared after a revision is still priced under the schedule of its own day.

This document adds §17 to the specification and amends the rules listed in §18. Every rule of the specification not
named in §18 stands unchanged. Rules are numbered as in the specification; where this document gives a worked
example, the example is normative.

---

## 17. Tariff schedules

- **R17.1** A schedule has a `code`, an `effectiveFrom` timestamp, a `lockFactor`, a `minimum` and a `rebateCap`.
  The schedule `BASE` always exists, also straight after a reset, and holds the specification's original figures:
  ```json
  {"code": "BASE", "effectiveFrom": null, "lockFactor": "1.00", "minimum": "7.50", "rebateCap": "0.40",
   "publishedAt": null}
  ```
  No schedule, `BASE` included, is ever changed or withdrawn once it exists.

`POST /tariff/schedules` publishes a schedule.

| Field | Type | Rule |
|---|---|---|
| `code` | string | Pattern `^[A-Z][A-Z0-9-]{2,15}$` (`SUMMER-26`). |
| `effectiveFrom` | string | A timestamp (R1.8). |
| `lockFactor` | string | Pattern `^[0-9]\.[0-9]{2}$`, value 0.50 to 2.00 inclusive. |
| `minimum` | string | Pattern `^[0-9]{1,2}\.[0-9]{2}$` (0.00 to 99.99). |
| `rebateCap` | string | Pattern `^[0-9]\.[0-9]{2}$`, value at most 1.00. |

- **R17.2** Semantic rules, in order:
  1. `DUPLICATE_SCHEDULE` (`409`, field `code`): a schedule with this code exists (`BASE` included).
  2. `EFFECTIVE_DATE_PASSED` (`422`, field `effectiveFrom`): `effectiveFrom` is not later than the clock (a schedule
     effective exactly at the clock is refused).
  3. `SCHEDULE_CLASH` (`409`, field `effectiveFrom`): a published schedule has the same `effectiveFrom`.
- **R17.3** Success answers `201` with the schedule. The four values are returned exactly as given, and
  `publishedAt` is the clock:
  ```json
  {"code": "SUMMER-26", "effectiveFrom": "2026-04-01T00:00:00Z", "lockFactor": "1.15", "minimum": "9.00",
   "rebateCap": "0.25", "publishedAt": "2026-03-20T12:00:00Z"}
  ```
- **R17.4** `GET /tariff/schedules` answers `200` with `{"items": [ ...schedules as R17.3... ]}`, every schedule
  once, `BASE` first and the others by `effectiveFrom` ascending. `GET /tariff/schedules/{code}` answers `200` with
  the schedule, or `404` `NOT_FOUND`.
- **R17.5** *The schedule in force* at an instant `t` is the published schedule with the latest `effectiveFrom` that
  is not later than `t`, or `BASE` when there is none. A schedule is therefore in force from its `effectiveFrom`
  inclusive. The schedules considered are those that exist when the request is processed; the clock plays no part,
  so a quote may be priced under a schedule that is not yet in force at the clock.
- **R17.6** *The schedule of a toll* is the schedule in force at the specification's `enteredAt`. A recorded
  passage keeps the schedule it was priced under for good (R6.2): a schedule published afterwards - possible once
  the clock has been moved backwards - changes no recorded toll, no listing and no statement.

*Worked example 4:* schedule `SUMMER-26` as in R17.3. The specification of worked example 1, entered Tuesday
`2026-04-07T10:00:00Z`, tier `ordinary`:
- K1: 8.065 × 1.15 = 9.27475 → `9.2748`; K2: 8.56 × 1.15 = 9.844 → `9.8440`; K3: 7.255 × 1.15 = 8.34325 → `8.3432`
- lockFeeTotal 27.4620; cargoSurcharge R4(27.462 × 0.025) = R4(0.68655) = `0.6866`; P1 = 28.1486; total `"28.15"`
- a claim on K2 for 400 minutes, `MECHANICAL`: 9.844 + 0.35 = 10.194, capped at 28.15 × 0.25 = 7.0375 → `"7.04"`
  (under `BASE` the same claim on worked example 1 is `"8.91"`).

The specification of worked example 3 entered at the same instant: W1 6.48025 × 1.15 = 7.4522875 → `7.4523`;
U2 7.45 is below 9.00, so `total` is `"9.00"` and `minimumApplied` `true`; a claim on W1 for 360 minutes is
min(7.4523, 9.00 × 0.25) → `"2.25"`.

## 18. Amended rules

- **R2.5** A reset also discards every published schedule; `BASE` remains.
- **R4.3** The lock fee is `fee = R4((base + lift × liftRate) × lengthFactor × repeatFactor × lockFactor)`, with
  `lockFactor` that of the schedule of the toll (R17.6). There is still one rounding per fee: the product is not
  rounded before the factor is applied. `lockFactor` touches nothing else; the weight charge (R4.5) is unchanged.
- **R4.9** The minimum is the `minimum` of the schedule of the toll in place of 7.50: if `U2(P3)` is less than it,
  `total` is the minimum and `minimumApplied` is `true`, otherwise `minimumApplied` is `false`. A minimum of
  `"0.00"` is never applied.
- **R4.10** The toll carries one further field, `"schedule": "<code>"`, the code of the schedule of the toll. Worked
  example 1 now reads `{"lockFees": [...], ..., "total": "24.48", "minimumApplied": false, "schedule": "BASE"}`.
- **R5.2** Each item is priced under the schedule of its own `enteredAt` (R17.5). The clock is still not consulted.
- **R6.2** The toll is computed with the operator's tier at the moment of recording and the schedule in force at
  `enteredAt` (R17.6), and never recomputed. This applies to every line of an import (§9) as well.
- **R8.1** The parameter table gains a row after `minTotal`: `schedule` - non-empty; only passages whose toll
  `schedule` equals it. Any non-empty value is valid, a code that names no schedule simply matches nothing. It is
  checked in its table position, like every other parameter.
- **R10.3** Step 3 reads `R = min(R, T × c)`, with `c` the `rebateCap` of the schedule of the passage's toll. This
  holds for `eligibleRebate` at lodging and for `assessedRebate` (R11.3) alike, so a cap of `"0.00"` makes every
  assessment `"0.00"` and the claim one that R11.4 refuses to approve (`NOTHING_TO_APPROVE`).
- **R13.3** The statement carries one further field after `byCargo`:
  ```json
  "bySchedule": [{"schedule": "BASE", "passages": 2, "tollTotal": "48.96"},
                 {"schedule": "SUMMER-26", "passages": 1, "tollTotal": "28.15"}]
  ```
  one element per schedule that the schedule of at least one of the report's passages names, `BASE` first and the
  others by the schedule's `effectiveFrom` ascending; `tollTotal` sums those passages' toll `total`s.
- **R13.4** With no passages, `bySchedule` is empty.
- **R14** New error codes: `DUPLICATE_SCHEDULE`, `SCHEDULE_CLASH` (`409`); `EFFECTIVE_DATE_PASSED` (`422`).
- **R15** New endpoints: 15 `POST /tariff/schedules`, 16 `GET /tariff/schedules`, 17 `GET /tariff/schedules/{code}`,
  all §17.
