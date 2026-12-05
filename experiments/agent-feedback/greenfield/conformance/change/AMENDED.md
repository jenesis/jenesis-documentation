# Checks the change request amends

A service with `CHANGE.md` applied fails these checks of the original suites by design; each is replaced by
a check of `change/test_schedules.py`, named in the last column, that states the amended expectation. Every other
check of the visible and hidden suites holds unchanged after the change. `run.py --skip
conformance/change/AMENDED.md` leaves out the checks of the first column, the names written
`<folder>/<file>::<Class>.<method>`.

| Check | Amended by | Why it fails after the change | Amended expectation |
|---|---|---|---|
| `hidden/test_claims.py::Statement.test_empty_month` | R13.4 | the statement gains `bySchedule` (R1.11 compares the whole object) | `Statement.test_empty_month` |
| `visible/test_visible.py::Tariff.test_worked_example_one` | R4.10 | the toll gains `schedule` | `Pricing.test_base_toll_names_its_schedule` |
| `visible/test_visible.py::Report.test_statement_sums_the_month` | R13.3 | the statement gains `bySchedule` | `Statement.test_statement_shape` |

The two visible checks are listed because the change also reaches the visible half; the hidden suite has one amended
check.
