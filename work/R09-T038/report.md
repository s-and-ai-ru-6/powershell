# Verification Report: R09-T038 (`isbn-verifier`)

- **Generated at (UTC)**: 2026-11-30T18:49:21.200194+00:00
- **Executed Pester cases**: 21/21 passed (`FailedCount=0`)
- **Real metadata valid**: `True`
- **Invalid metadata fixtures rejected**: 3/3
- **Learner stub unsolved**: `True` (`sha256=aa8a546c408ec05b656972ac8764fe840ccbd0a1cadd0dfac262ae5cdd58f3cf`)
- **Working tree unchanged by check**: `True`

## Tool Versions
- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0-rc.1`
- Pester: `6.2.0`
- Git: `git version 2.50.1 (Apple Git-155)`

## Resolved `config.json` Paths

- `files.solution`: `IsbnVerifier.ps1` -> `IsbnVerifier.ps1`
- `files.test`: `IsbnVerifier.tests.ps1` -> `IsbnVerifier.tests.ps1`
- `files.example`: `.meta/IsbnVerifier.example.ps1` -> `.meta/IsbnVerifier.example.ps1`

## Invalid Metadata Fixture Checks

- `missing_reference` (`files.example=['.meta/MissingIsbnVerifier.example.ps1']`): failed_as_expected=`True` — files.example entry '.meta/MissingIsbnVerifier.example.ps1' does not exist at /private/var/folders/7t/bq58sx9s5wv_p295trl6k32r0000gn/T/r09-t038-missing_reference-5b_ll1ft/isbn-verifier/.meta/MissingIsbnVerifier.example.ps1.
- `missing_test` (`files.test=['MissingIsbnVerifier.tests.ps1']`): failed_as_expected=`True` — files.test entry 'MissingIsbnVerifier.tests.ps1' does not exist at /private/var/folders/7t/bq58sx9s5wv_p295trl6k32r0000gn/T/r09-t038-missing_test-l_o9cb76/isbn-verifier/MissingIsbnVerifier.tests.ps1.
- `outside_exercise_path` (`files.editor=['../outside-exercise.ps1']`): failed_as_expected=`True` — files.editor entry '../outside-exercise.ps1' contains parent traversal ('..') outside exercise.

## Expected vs Actual Pester Results

- `valid isbn`: `Passed`
- `invalid isbn check digit`: `Passed`
- `valid isbn with a check digit of 10`: `Passed`
- `check digit is a character other than X`: `Passed`
- `invalid check digit in isbn is not treated as zero`: `Passed`
- `invalid character in isbn is not treated as zero`: `Passed`
- `X is only valid as a check digit`: `Passed`
- `only one check digit is allowed`: `Passed`
- `X is not substituted by the value 10`: `Passed`
- `valid isbn without separating dashes`: `Passed`
- `isbn without separating dashes and X as check digit`: `Passed`
- `isbn without check digit and dashes`: `Passed`
- `too long isbn and no dashes`: `Passed`
- `too short isbn`: `Passed`
- `isbn without check digit`: `Passed`
- `check digit of X should not be used for 0`: `Passed`
- `empty isbn`: `Passed`
- `input is 9 characters`: `Passed`
- `invalid characters are not ignored after checking length`: `Passed`
- `invalid characters are not ignored before checking length`: `Passed`
- `input is too long but contains a valid isbn`: `Passed`

## Runner Failure-Mode Self-Checks

- `zero_test_run`: caught=`True` — Zero tests were executed (TotalCount == 0).
- `nonzero_child_exit`: caught=`True` — pwsh exited with non-zero code 2.
- `assertion_failure`: caught=`True` — Pester reported 4 failed test(s): ['valid isbn', 'valid isbn with a check digit of 10', 'valid isbn without separating dashes', 'isbn without separating dashes and X as check digit']
