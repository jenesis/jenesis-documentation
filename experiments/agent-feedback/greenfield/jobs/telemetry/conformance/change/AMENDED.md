# Checks the change request amends

None. Every check of the visible and hidden suites holds unchanged after `CHANGE.md` is applied: the change adds an
endpoint and new `step` values, and the amended merge rules read rollups only where a step or a fleet range holds a
whole block, which no original check reaches. `run.py --skip conformance/change/AMENDED.md` therefore leaves nothing
out; the file exists so that the phase-two scoring reads it as it reads the navigation job's.

| Check | Amended by | Why it fails after the change | Amended expectation |
|---|---|---|---|
