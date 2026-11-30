# Verification & Cost Report: R09-T035 (`dot-dsl`)

- **Generated at (UTC)**: 2026-11-30T18:39:49.659965+00:00
- **tests.toml present**: `False` (all 8 cases discovered from `DotDsl.tests.ps1`)
- **Executed Pester cases**: 8/8 passed (`FailedCount=0`)
- **Learner stub unsolved**: `True` (`sha256=4b42a0596d2e38d74363e50423e4e557058a741baadbc90fcc7807a702999d44`)
- **Working tree unchanged by check**: `True`

## Tool Versions
- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0-rc.1`
- Pester: `6.2.0`
- Git: `git version 2.50.1 (Apple Git-155)`

## Process Startup & Compilation (Separated from Algorithm Work)
- Bare `pwsh` startup (5 runs): median `70.078 ms` (range `69.492..72.567 ms`)
- Script parse / class compilation `. ./DotDsl.ps1` (5 runs): median `3.054 ms` (range `2.949..4.63 ms`)

## Algorithm Scaling Across 3 Domain Input Sizes

| N (items) | Nodes / Edges / Attrs | Switch checks | Prior-element copies | Reps | Median (ms) | Range (ms) |
|---|---|---|---|---|---|---|
| 100 | 60 / 30 / 10 | 150 | 2250 | 7 | 0.673 | 0.646..0.886 |
| 400 | 240 / 120 / 40 | 600 | 36600 | 7 | 5.463 | 5.071..6.183 |
| 1600 | 960 / 480 / 160 | 2400 | 588000 | 7 | 64.153 | 20.784..102.363 |

## Expected vs Actual Pester Results

- `empty graph`: `Passed`
- `graph with one node`: `Passed`
- `graph with one node with keywords`: `Passed`
- `graph with one edge`: `Passed`
- `graph with one edge with attribute`: `Passed`
- `graph with one attribute`: `Passed`
- `graph with attributes`: `Passed`
- `unknown item in graph throw error`: `Passed`

## Failure-Mode Self-Checks

- `zero_test_run`: caught=`True` — Zero tests were executed (TotalCount == 0).
- `nonzero_child_exit`: caught=`True` — pwsh exited with non-zero code 2.
- `assertion_failure`: caught=`True` — Pester reported 7 failed test(s): ['graph with one node', 'graph with one node with keywords', 'graph with one edge', 'graph with one edge with attribute', 'graph with one attribute', 'graph with attributes', 'unknown item in graph throw error']
