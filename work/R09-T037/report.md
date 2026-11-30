# Verification Report: R09-T037 (`linked-list`)

- **Generated at (UTC)**: 2026-11-30T18:47:28.070911+00:00
- **Executed Pester cases**: 24/24 passed (`FailedCount=0`)
- **Micro-examples verified**: 2/2 passed
- **Learner stub unsolved**: `True` (`sha256=e7f1d8369baac11e2455c59a0eaef9c20a516d826c3465547ce591d01d08b490`)
- **Working tree unchanged by check**: `True`

## Tool Versions
- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0-rc.1`
- Pester: `6.2.0`
- Git: `git version 2.50.1 (Apple Git-155)`

## Micro-Examples (Extracted from `.docs/hints.md`)

| # | Expected | Actual | Passed |
|---|---|---|---|
| 1 | `7` | `7` | True |
| 2 | `True` | `True` | True |

## Expected vs Actual Pester Results

- `pop gets element from the list`: `Passed`
- `push/pop respectively add/remove at the end of the list`: `Passed`
- `shift gets an element from the list`: `Passed`
- `shift gets first element from the list`: `Passed`
- `unshift adds element at start of the list`: `Passed`
- `pop, push, shift, and unshift can be used in any order`: `Passed`
- `count an empty list`: `Passed`
- `count a list with items`: `Passed`
- `count is correct after mutation`: `Passed`
- `popping to empty doesn't break the list`: `Passed`
- `shifting to empty doesn't break the list`: `Passed`
- `deletes the only element`: `Passed`
- `deletes the element with the specified value from the list`: `Passed`
- `deletes the element with the specified value from the list, re-assigns tail`: `Passed`
- `deletes the element with the specified value from the list, re-assigns head`: `Passed`
- `deletes the first of two elements`: `Passed`
- `deletes the second of two elements`: `Passed`
- `delete does not modify the list if the element is not found`: `Passed`
- `deletes only the first occurrence`: `Passed`
- `pop empty list raise error`: `Passed`
- `can return with pop and then raise error if empty`: `Passed`
- `shift empty list raise error`: `Passed`
- `can return with shift and then raise error if empty`: `Passed`
- `delete empty list raise error`: `Passed`

## Failure-Mode Self-Checks

- `zero_test_run`: caught=`True` — Zero tests were executed (TotalCount == 0).
- `nonzero_child_exit`: caught=`True` — pwsh exited with non-zero code 2.
- `assertion_failure`: caught=`True` — Pester reported 22 failed test(s): ['pop gets element from the list', 'push/pop respectively add/remove at the end of the list', 'shift gets an element from the list', 'shift gets first element from the list', 'unshift adds element at start of the list', 'pop, push, shift, and unshift can be used in any order', 'count a list with items', 'count is correct after mutation', "popping to empty doesn't break the list", "shifting to empty doesn't break the list", 'deletes the element with the specified value from the list', 'deletes the element with the specified value from the list, re-assigns tail', 'deletes the element with the specified value from the list, re-assigns head', 'deletes the first of two elements', 'deletes the second of two elements', 'delete does not modify the list if the element is not found', 'deletes only the first occurrence', 'pop empty list raise error', 'can return with pop and then raise error if empty', 'shift empty list raise error', 'can return with shift and then raise error if empty', 'delete empty list raise error']
