# R09-T059 Verification Report

- **Timestamp (UTC)**: `2026-11-30T12:17:21.552158+00:00`
- **Overall Passed**: `True`

## Tool Versions

- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0`
- Pester: `6.2.0`
- Platform: `macOS-27.2.1-arm64-arm-64bit`

## Inputs

- Config: `exercises/practice/alphametics/.meta/config.json`
- Solution stub: `Alphametics.ps1` (unsolved: `True`, sha256: `4bcde29b5cb2d16a8d67a188bce23f00c18a7b63dd49ed4407645aef9f3509e7`)
- Test file: `Alphametics.tests.ps1`
- Reference example: `.meta/Alphametics.example.ps1`

## Expected vs Actual Results

| Check | Expected | Actual | Exit Code | Total | Executed | Passed | Failed | Skipped | Temp Cleaned | Hashes Unchanged |
|---|---|---|---|---|---|---|---|---|---|---|
| `real_reference` | Pass (exit 0, Failed=0, Total>0) | Pass | `0` | `10` | `9` | `9` | `0` | `1` | `True` | `True` |
| `deliberate_failure` | Fail (exit != 0, Failed>0) | Fail | `1` | `10` | `9` | `0` | `9` | `1` | `True` | `True` |
| `zero_test_selection` | Fail (exit != 0, Total==0) | Fail | `1` | `10` | `0` | `0` | `0` | `0` | `True` | `True` |

## Named Cases (Reference Run)

- `Alphametics test cases.puzzle with three letters`: `Passed`
- `Alphametics test cases.solution must have unique value for each letter`: `Passed`

## Assertions

- `stub_is_unsolved`: `True`
- `real_reference_passed`: `True`
- `real_reference_nonzero_cases`: `True`
- `named_cases_passed`: `True`
- `deliberate_failure_caught`: `True`
- `zero_test_caught`: `True`
- `temp_dirs_cleaned`: `True`
- `learner_hashes_unchanged`: `True`
