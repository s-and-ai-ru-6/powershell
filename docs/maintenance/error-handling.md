# Error Handling Maintenance Guide (`R09-T043`)

## Exercise Scope and Maintained Files

`exercises/practice/error-handling` is a PowerShell-specific exercise (no `.meta/tests.toml` canonical spec file exists). Paths are declared in `exercises/practice/error-handling/.meta/config.json`:

- **Learner stub (must remain unsolved):** `exercises/practice/error-handling/ErrorHandling.ps1`
- **Pester test suite:** `exercises/practice/error-handling/ErrorHandling.tests.ps1` (`Describe "ErrorHandling test cases"`, 6 `It` blocks)
- **Reference implementation:** `exercises/practice/error-handling/.meta/ErrorHandling.example.ps1`
- **Hints:** `exercises/practice/error-handling/.docs/hints.md`

## Documented Mutant and Rejecting Test

| Field | Value |
| --- | --- |
| Target function | `NonTerminationError` in `exercises/practice/error-handling/.meta/ErrorHandling.example.ps1` (line 32) |
| Original code | `Write-Error "Error: This is a non termination error"` |
| Mutated code | `throw "Error: This is a non termination error"` |
| Mistaken assumption | Treating `throw` as a non-terminating error that `$ErrorActionPreference = "SilentlyContinue"` suppresses |
| Rejecting test ID | `ErrorHandling test cases` -> `It "non terminal error"` (`ErrorHandling.tests.ps1`, lines 12–20) |
| Smallest rejecting input | Calling `NonTerminationError` with 0 arguments under `$ErrorActionPreference = "SilentlyContinue"` |

### Expected Behavior: Original vs. Mutant

- **Original reference:**
  - All 6 tests in `Describe "ErrorHandling test cases"` pass (`6/6` passed, `0` failed), including `non terminal error` and `ValueErrorHandling : valid input`.
  - `NonTerminationError` writes a non-terminating error record to `$Error`, `$ErrorActionPreference = "SilentlyContinue"` suppresses console error output without aborting execution, and `$Error.Count | Should -BeGreaterThan 0` succeeds.
- **Mutated reference:**
  - Fails specifically on `ErrorHandling test cases.non terminal error` (`5/6` passed, `1/6` failed; `ValueErrorHandling : valid input` still passes).
  - Because `throw` always raises a terminating exception regardless of `$ErrorActionPreference`, execution aborts inside `NonTerminationError` and Pester records an unhandled `RuntimeException` (`Error: This is a non termination error`) before reaching the `$Error.Count` assertion.

## Verification

Run the automated verification harness from the repository root:

```bash
python3 work/R09-T043/check.py
```

Evidence (tool versions, inputs, original vs. mutant outcomes, learner file hashes, and failure-mode checks) is written to `work/R09-T043/results.json`.
