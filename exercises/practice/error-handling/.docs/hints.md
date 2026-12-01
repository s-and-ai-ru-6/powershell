# Hints

## General

- PowerShell distinguishes between **non-terminating errors** (written to the error stream and recorded in `$Error`, allowing execution to continue unless `$ErrorActionPreference = 'Stop'` is active) and **terminating errors** (`throw`, or a cmdlet invoked with `-ErrorAction Stop`, which halt execution and can be caught with `try` / `catch`).

## Non-terminating vs. terminating errors (`NonTerminationError`)

- **Mistaken assumption:** Using `throw` inside `NonTerminationError` will still be suppressed when the caller sets `$ErrorActionPreference = 'SilentlyContinue'`.
- **Actual contract:** `throw` always raises a **terminating** error regardless of `$ErrorActionPreference`, so calling `NonTerminationError` under `$ErrorActionPreference = 'SilentlyContinue'` will abort the test instead of continuing to inspect `$Error`.
- Use a non-terminating error emitter so the message is recorded in `$Error[0].Exception.Message` without terminating the caller.
- **Diagnostic check (smallest input):** Run the function with no arguments after clearing `$Error`:

  ```powershell
  $Error.Clear()
  $ErrorActionPreference = 'SilentlyContinue'
  NonTerminationError
  $Error.Count
  ```

  Expected: execution reaches `$Error.Count` without throwing, `$Error.Count` is greater than `0`, and `$Error[0].Exception.Message` contains `"Error: This is a non termination error"`.

## Valid vs. invalid input handling (`ValueErrorHandling`)

- When calling `ValidateAge -Age $Age`, valid inputs (such as `-Age 25`) should return the formatted age string from `ValidateAge` without throwing.
- Invalid inputs (non-integer or `< 18`) cause `ValidateAge` to raise a terminating parameter-validation error that must be caught and mapped to the expected error string.
