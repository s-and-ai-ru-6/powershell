# Armstrong Numbers Maintenance Guide

## Source of Truth and File Ownership

The PowerShell track does **not** use a per-exercise Jinja or automated `.tests.ps1` test generator. Instead, canonical metadata and Pester tests are maintained as follows:

| File | Ownership | How Updated |
| --- | --- | --- |
| `exercises/practice/armstrong-numbers/.meta/tests.toml` | Auto-synced (`configlet`) | `bin/fetch-configlet && bin/configlet sync --exercise armstrong-numbers` |
| `exercises/practice/armstrong-numbers/ArmstrongNumbers.tests.ps1` | Hand-maintained | Edited manually to match enabled cases in `.meta/tests.toml` |
| `exercises/practice/armstrong-numbers/.meta/ArmstrongNumbers.example.ps1` | Hand-maintained | Reference implementation tested in CI |
| `exercises/practice/armstrong-numbers/ArmstrongNumbers.ps1` | Hand-maintained | Unsolved learner stub (must remain unsolved) |
| `exercises/practice/armstrong-numbers/.meta/config.json` | Hand-maintained | Declares `solution`, `test`, and `example` relative paths |
| `exercises/practice/armstrong-numbers/.docs/instructions.md` | Auto-synced (`configlet`) | Synced from Exercism `problem-specifications` |

## Reproduction and Verification Commands

1. **Sync canonical test selection metadata (optional when `configlet` is fetched):**

   ```bash
   ./bin/fetch-configlet
   ./bin/configlet sync --exercise armstrong-numbers
   ```

2. **Run the focused regeneration and isolated Pester check:**

   ```bash
   python3 tools/course_checks/r09-t042.py
   ```

3. **Run the assignment verification harness (records `work/R09-T042/results.json`):**

   ```bash
   python3 work/R09-T042/check.py
   ```

4. **Track-wide CI entry point (`bin/run-tests.ps1`):**

   Called by `.github/workflows/ci.yml` using `pwsh`. For each exercise under `exercises/practice/`, it copies `*.tests.ps1` and `.meta/*.example.ps1` (renaming `.example.ps1` to `.ps1`) into a temporary directory and runs `Invoke-Pester $tmpDir.FullName -PassThru`, failing if `TotalCount -eq 0` or `FailedCount -ne 0`.

## Timestamp Normalization

When regenerating/copying test files into two fresh temporary workspaces (`copy_a` and `copy_b`), any generated timestamp header or execution timestamp lines (for example `# Generated: <ISO-8601>` or Pester `ExecutedAt` fields) are normalized to a fixed placeholder before comparing file contents byte-for-byte. All test names, assertions, and case ordering must be identical.

## Case-to-Output Mapping (`tests.toml` -> `ArmstrongNumbers.tests.ps1`)

The `Describe` container in `exercises/practice/armstrong-numbers/ArmstrongNumbers.tests.ps1` is:

- `Describe "Test Invoke-ArmstrongNumbers.ps1"` (`ArmstrongNumbers.tests.ps1` line 5)

| Canonical UUID (`tests.toml`) | `tests.toml` `description` | Included | `ArmstrongNumbers.tests.ps1` `It` block | Input (`-Number`) | Expected Result |
| --- | --- | --- | --- | --- | --- |
| `c1ed103c-258d-45b2-be73-d8c6d9580c7b` | `Zero is an Armstrong number` | `true` (default) | `It "Zero is an Armstrong number"` (lines 6–10) | `0` | `$true` (`Should -BeTrue`) |
| `579e8f03-9659-4b85-a1a2-d64350f6b17a` | `Single-digit numbers are Armstrong numbers` | `true` (default) | `It "Single-digit numbers are Armstrong numbers"` (lines 12–16) | `5` | `$true` (`Should -BeTrue`) |
| `2d6db9dc-5bf8-4976-a90b-b2c2b9feba60` | `There are no two-digit Armstrong numbers` | `true` (default) | `It "There are no two-digit Armstrong numbers"` (lines 18–22) | `10` | `$false` (`Should -BeFalse`) |
| `509c087f-e327-4113-a7d2-26a4e9d18283` | `Three-digit number that is an Armstrong number` | `true` (default) | `It "Three-digit number that is an Armstrong number"` (lines 24–28) | `153` | `$true` (`Should -BeTrue`) |
| `7154547d-c2ce-468d-b214-4cb953b870cf` | `Three-digit number that is not an Armstrong number` | `true` (default) | `It "Three-digit number that is not an Armstrong number"` (lines 30–34) | `100` | `$false` (`Should -BeFalse`) |
| `6bac5b7b-42e9-4ecb-a8b0-4832229aa103` | `Four-digit number that is an Armstrong number` | `true` (default) | `It "Four-digit number that is an Armstrong number"` (lines 36–40) | `9474` | `$true` (`Should -BeTrue`) |
| `eed4b331-af80-45b5-a80b-19c9ea444b2e` | `Four-digit number that is not an Armstrong number` | `true` (default) | `It "Four-digit number that is not an Armstrong number"` (lines 42–46) | `9475` | `$false` (`Should -BeFalse`) |
| `f971ced7-8d68-4758-aea1-d4194900b864` | `Seven-digit number that is an Armstrong number` | `true` (default) | `It "Seven-digit number that is an Armstrong number"` (lines 48–52) | `9926315` | `$true` (`Should -BeTrue`) |
| `7ee45d52-5d35-4fbd-b6f1-5c8cd8a67f18` | `Seven-digit number that is not an Armstrong number` | `true` (default) | `It "Seven-digit number that is not an Armstrong number"` (lines 54–58) | `9926314` | `$false` (`Should -BeFalse`) |
| `5ee2fdf8-334e-4a46-bb8d-e5c19c02c148` | `Armstrong number containing seven zeroes` | `false` (`include = false`) | Not present (excluded) | — | — |
| `12ffbf10-307a-434e-b4ad-c925680e1dd4` | `The largest and last Armstrong number` | `false` (`include = false`) | Not present (excluded) | — | — |

### Named Anchor Cases

- **`Test Invoke-ArmstrongNumbers.ps1`**: Top-level `Describe` block in [ArmstrongNumbers.tests.ps1](../../exercises/practice/armstrong-numbers/ArmstrongNumbers.tests.ps1), dot-sourcing `./ArmstrongNumbers.ps1` via `BeforeAll`.
- **`Zero is an Armstrong number`**: Sourced from `tests.toml` UUID `c1ed103c-258d-45b2-be73-d8c6d9580c7b`, implemented in `ArmstrongNumbers.tests.ps1` lines 6–10.
- **`Single-digit numbers are Armstrong numbers`**: Sourced from `tests.toml` UUID `579e8f03-9659-4b85-a1a2-d64350f6b17a`, implemented in `ArmstrongNumbers.tests.ps1` lines 12–16.
