# Relative Distance Maintenance Guide

## Source of Truth and File Ownership

The Exercism PowerShell track does **not** use a per-exercise Jinja or automated `.tests.ps1` test generator. Instead, canonical metadata and Pester tests are maintained as follows:

| File | Ownership | How Updated |
| --- | --- | --- |
| `exercises/practice/relative-distance/.meta/tests.toml` | Auto-synced (`configlet`) | `./bin/fetch-configlet && ./bin/configlet sync -e relative-distance` |
| `exercises/practice/relative-distance/.docs/instructions.md` | Auto-synced (`configlet`) | Synced from Exercism `problem-specifications` via `configlet sync` |
| `exercises/practice/relative-distance/.docs/introduction.md` | Auto-synced (`configlet`) | Synced from Exercism `problem-specifications` via `configlet sync` |
| `exercises/practice/relative-distance/RelativeDistance.tests.ps1` | Hand-maintained | Edited manually to match enabled cases in `.meta/tests.toml` |
| `exercises/practice/relative-distance/.meta/RelativeDistance.example.ps1` | Hand-maintained | Reference implementation validated by CI |
| `exercises/practice/relative-distance/RelativeDistance.ps1` | Hand-maintained | Unsolved learner stub (`Throw "Please implement this function"`) |
| `exercises/practice/relative-distance/.meta/config.json` | Hand-maintained | Declares `solution`, `test`, and `example` relative paths |

## Reproduction and Verification Commands

1. **Fetch `configlet` and sync canonical metadata (optional when `problem-specifications` cache/network is available):**

   ```bash
   ./bin/fetch-configlet
   ./bin/configlet sync -e relative-distance
   ./bin/configlet lint
   ```

2. **Run the focused regeneration and isolated Pester verification check:**

   ```bash
   python3 tools/course_checks/r09-t052.py
   ```

3. **Run the assignment check harness (records `work/R09-T052/results.json`):**

   ```bash
   python3 work/R09-T052/check.py
   ```

4. **Track-wide CI entry point (`bin/run-tests.ps1`):**

   Invoked by `.github/workflows/ci.yml` on `ubuntu-26.04` and `windows-2022` via `pwsh`. It copies each exercise's `*.tests.ps1` and `.meta/*.example.ps1` (renamed to the solution filename) into a temporary directory and runs `Invoke-Pester $tmpDir.FullName -PassThru`, failing if `TotalCount -eq 0` or `FailedCount -ne 0`.

## Timestamp Normalization

When reproducing the exercise test files across two fresh temporary workspaces (`copy_a` and `copy_b`), any generated timestamp header or Pester execution timestamp lines (for example `# Generated: <ISO-8601>` or `ExecutedAt`) are normalized to a fixed placeholder (`# Generated: <NORMALIZED_TIMESTAMP>`) before comparing `RelativeDistance.tests.ps1` and `.meta/tests.toml` byte-for-byte. All test names, assertions, and case ordering must match identically.

## Case-to-Output Mapping (`tests.toml` -> `RelativeDistance.tests.ps1`)

The `Describe` container in `exercises/practice/relative-distance/RelativeDistance.tests.ps1` is:

- `Describe "RelativeDistance test cases"` (`RelativeDistance.tests.ps1` line 5)

Anchored and enabled cases mapped from `exercises/practice/relative-distance/.meta/tests.toml` to `exercises/practice/relative-distance/RelativeDistance.tests.ps1`:

| Canonical UUID (`tests.toml`) | `tests.toml` `description` | Included | `RelativeDistance.tests.ps1` `It` block | Key Inputs (`PersonA`, `PersonB`) | Expected Output |
| --- | --- | --- | --- | --- | --- |
| `4a1ded74-5d32-47fb-8ae5-321f51d06b5b` | `Direct parent-child relation` | `true` (default) | `It "Direct parent-child relation"` (lines 6–14) | `Vera`, `Tomoko` | `1` (`Should -Be 1`) |
| `30d17269-83e9-4f82-a0d7-8ef9656d8dce` | `Sibling relationship` | `true` (default) | `It "Sibling relationship"` (lines 16–23) | `Olga`, `Yassin` | `1` (`Should -Be 1`) |
| `8dffa27d-a8ab-496d-80b3-2f21c77648b5` | `Two degrees of separation, grandchild` | `true` (default) | `It "Two degrees of separation, grandchild"` (lines 25–33) | `Khadija`, `Rami` | `2` (`Should -Be 2`) |
| `34e56ec1-d528-4a42-908e-020a4606ee60` | `Unrelated individuals` | `true` (default) | `It "Unrelated individuals"` (lines 35–43) | `Priya`, `Kaito` | `$null` (`Should -Be $null`) |
| `93ffe989-bad2-48c4-878f-3acb1ce2611b` | `Complex graph, cousins` | `true` (default) | `It "Complex graph, cousins"` (lines 45–103) | `Dimitri`, `Fabio` | `9` (`Should -Be 9`) |
| `2cc2e76b-013a-433c-9486-1dbe29bf06e5` | `Complex graph, no shortcut, far removed nephew` | `true` (default) | `It "Complex graph, no shortcut, far removed nephew"` (lines 105–163) | `Lucia`, `Jun` | `14` (`Should -Be 14`) |
| `46c9fbcb-e464-455f-a718-049ea3c7400a` | `Complex graph, some shortcuts, cross-down and cross-up, cousins several times removed, with unrelated family tree` | `true` (default) | `It "Complex graph, some shortcuts, cross-down and cross-up, cousins several times removed, with unrelated family tree"` (lines 165–222) | `Wyatt`, `Xia` | `12` (`Should -Be 12`) |

### Anchored Cases Summary

- **`RelativeDistance test cases`**: Top-level `Describe` block in `exercises/practice/relative-distance/RelativeDistance.tests.ps1` (line 5).
- **`Direct parent-child relation`**: Defined in `.meta/tests.toml` (`4a1ded74-5d32-47fb-8ae5-321f51d06b5b`) and implemented at `RelativeDistance.tests.ps1` lines 6–14 (`Vera` -> `Tomoko`, expected `1`).
- **`Sibling relationship`**: Defined in `.meta/tests.toml` (`30d17269-83e9-4f82-a0d7-8ef9656d8dce`) and implemented at `RelativeDistance.tests.ps1` lines 16–23 (`Olga`, `Yassin` under parent `Dalia`, expected `1`).
