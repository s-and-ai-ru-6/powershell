# R09-T058 Verification Report (`series`)

## Tool Versions
- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0`
- Pester: `6.2.0`

## Real Metadata & Stub Check
- Config path: `exercises/practice/series/.meta/config.json`
- Resolved solution: `exercises/practice/series/Series.ps1` (unsolved stub verified)
- Resolved test: `exercises/practice/series/Series.tests.ps1`
- Resolved example: `exercises/practice/series/.meta/Series.example.ps1`

## Invalid Metadata Fixtures
| Fixture | Expected | Actual | Status |
| --- | --- | --- | --- |
| `missing-reference` | MetadataValidationError containing 'Declared file does not exist for files.example' | `Declared file does not exist for files.example: .meta/Missing.example.ps1 (/private/var/folders/vr/0wtl1wxj3lxf9l09w7p4mnrw0000gp/T/series_fixtures_ss4211wv/series/.meta/Missing.example.ps1)` | PASS |
| `missing-test` | MetadataValidationError containing 'Declared file does not exist for files.test' | `Declared file does not exist for files.test: Missing.tests.ps1 (/private/var/folders/vr/0wtl1wxj3lxf9l09w7p4mnrw0000gp/T/series_fixtures_ss4211wv/series/Missing.tests.ps1)` | PASS |
| `outside-exercise` | MetadataValidationError containing "Parent traversal ('..') rejected in files.solution" | `Parent traversal ('..') rejected in files.solution: ../pangram/Pangram.ps1` | PASS |

## Pester Execution Against Reference (Temporary Copy)
- Executed cases: `11`
- Passed: `11`
- Failed: `0`
- Skipped: `0`

| Test Case | Result |
| --- | --- |
| `Test Get-Slices.Passing Tests.slices of one from one` | Passed |
| `Test Get-Slices.Passing Tests.slices of one from two` | Passed |
| `Test Get-Slices.Passing Tests.slices of two` | Passed |
| `Test Get-Slices.Passing Tests.slices of two overlapping` | Passed |
| `Test Get-Slices.Passing Tests.slices can include duplicates` | Passed |
| `Test Get-Slices.Passing Tests.slices of long series` | Passed |
| `Test Get-Slices.Invalid Inputs.slice length is too large` | Passed |
| `Test Get-Slices.Invalid Inputs.slice length is way too large` | Passed |
| `Test Get-Slices.Invalid Inputs.slice length cannot be zero` | Passed |
| `Test Get-Slices.Invalid Inputs.slice length cannot be negative` | Passed |
| `Test Get-Slices.Invalid Inputs.empty series is invalid` | Passed |

## Failure-Mode Self-Checks
| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| `zero-test-run` | PesterExecutionError (TotalCount == 0) | `Zero-test run detected: TotalCount == 0` | PASS |
| `non-zero-child-exit` | PesterExecutionError (non-zero exit code 2) | `pwsh exited with non-zero code 2.` | PASS |
| `assertion-failure` | PesterExecutionError (FailedCount > 0) | `Test assertion failure: FailedCount == 1` | PASS |
