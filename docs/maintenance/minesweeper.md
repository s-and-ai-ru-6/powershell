# Minesweeper Exercise Maintenance & Test-Generation Guide

## Overview

This document specifies the exact test-generation route, authoritative input files, case-to-output mapping, and reproducibility verification process for `exercises/practice/minesweeper`.

The PowerShell track does not use per-exercise Jinja templates; test cases are maintained in Pester format (`exercises/practice/minesweeper/Minesweeper.tests.ps1`) derived from canonical test definitions in Exercism's `problem-specifications` and synced via `tests.toml`. The focused regeneration check [`tools/course_checks/r09-t032.py`](../../tools/course_checks/r09-t032.py) verifies that the entire test generation path is reproducible across runs without dropping any cases.

---

## Exact Generation & Reproduction Commands

### 1. Reusable Generation & Reproducibility Check
To verify test reproducibility in two isolated temporary directories and ensure no cases are dropped:

```bash
python3 tools/course_checks/r09-t032.py
```

To output the regenerated Pester test file directly:

```bash
python3 tools/course_checks/r09-t032.py --generate
```

### 2. Isolated Verification Runner
To execute the automated course check against the reference implementation in an isolated temporary directory:

```bash
python3 work/R09-T032/check.py
```

### 3. Track Test Suite Execution (PowerShell / Pester)
To execute the Pester test suite directly using PowerShell 7+:

```powershell
pwsh -Command "Invoke-Pester -Path 'exercises/practice/minesweeper/Minesweeper.tests.ps1' -PassThru"
```

---

## Authoritative Input Files

| File Path | Role & Origin | Maintenance Status |
| :--- | :--- | :--- |
| `exercises/practice/minesweeper/.meta/config.json` | Manifest declaring solution, test, and example file paths | Hand-maintained |
| `exercises/practice/minesweeper/.meta/tests.toml` | UUID-based test case manifest tracking inclusion/exclusion from canonical data | Synced via `configlet sync --tests` |
| `exercises/practice/minesweeper/.docs/instructions.md` | Problem description synced from `problem-specifications` | Synced via `configlet sync --docs` |
| `exercises/practice/minesweeper/.meta/Minesweeper.example.ps1` | Reference implementation used for CI test execution | Hand-maintained |
| `exercises/practice/minesweeper/Minesweeper.ps1` | Learner stub function `Get-Annotate` (throws exception) | Must remain unsolved |
| `exercises/practice/minesweeper/Minesweeper.tests.ps1` | Maintained Pester test suite (14 test cases) | Maintained reference / generated |
| `problem-specifications/exercises/minesweeper/canonical-data.json` | Cross-track canonical test definitions | Upstream Exercism specification |

---

## Identification & Source of the Three Anchor Cases

The test generation and verification harness is anchored on three key cases:

1. **`Minesweeper test cases`**:
   - **Source**: The top-level Pester `Describe "Minesweeper test cases"` block in `exercises/practice/minesweeper/Minesweeper.tests.ps1`.
   - **Role**: Container grouping all test cases for this exercise. It declares a `BeforeAll` block that dot-sources `./Minesweeper.ps1` to load `Get-Annotate`.
   - **Reproduction**: Reproduced as the outer describe block in the generated suite.

2. **`no rows`**:
   - **Source**: Canonical case UUID `0c5ec4bd-dea7-4138-8651-1203e1cb9f44` in Exercism `problem-specifications/exercises/minesweeper/canonical-data.json`, tracked in `.meta/tests.toml`.
   - **Input**: `$got = Get-Annotate -Minefield @()` (empty array).
   - **Expected**: `$null` or empty array.
   - **Assertion**: `$got | Should -BeNullOrEmpty`.

3. **`no columns`**:
   - **Source**: Canonical case UUID `650ac4c0-ad6b-4b41-acde-e4ea5852c3b8` in Exercism `problem-specifications/exercises/minesweeper/canonical-data.json`, tracked in `.meta/tests.toml`.
   - **Input**: `$got = Get-Annotate -Minefield @("")` (array containing a single empty string).
   - **Expected**: `@("")`.
   - **Assertion**: `$got | Should -BeExactly $want`.

---

## Full Case-to-Output Mapping (All 14 Test Cases)

| # | Case Description | Source / UUID | Input `Minefield` | Expected Output | Assertion Type |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `no rows` | Canonical (`0c5ec4bd-...`) | `@()` | `$null` / `@()` | `Should -BeNullOrEmpty` |
| 2 | `no columns` | Canonical (`650ac4c0-...`) | `@("")` | `@("")` | `Should -BeExactly $want` |
| 3 | `no mines` | Canonical (`6fbf8f6d-...`) | 3 rows of 3 spaces | 3 rows of 3 spaces | `Should -BeExactly $want` |
| 4 | `minefield with only mines` | Canonical (`61aff1c4-...`) | 3 rows of `***` | 3 rows of `***` | `Should -BeExactly $want` |
| 5 | `mine surrounded by spaces` | Canonical (`84167147-...`) | 3x3 with center `*` | `"111", "1*1", "111"` | `Should -BeExactly $want` |
| 6 | `space surrounded by mines` | Canonical (`cb878f35-...`) | 3x3 with center space | `"***", "*8*", "***"` | `Should -BeExactly $want` |
| 7 | `horizontal line` | Canonical (`7037f483-...`) | `@(" * * ")` | `@("1*2*1")` | `Should -BeExactly $want` |
| 8 | `horizontal line, mines at edges` | Canonical (`e359820f-...`) | `@("*   *")` | `@("*1 1*")` | `Should -BeExactly $want` |
| 9 | `vertical line` | Canonical (`c5198b50-...`) | 5 rows of 1 col (`" ", "*", ...`) | `"1", "*", "2", "*", "1"` | `Should -BeExactly $want` |
| 10 | `vertical line, mines at edges` | Canonical (`0c79a64d-...`) | 5 rows of 1 col (`"*", " ", ...`) | `"*", "1", " ", "1", "*"` | `Should -BeExactly $want` |
| 11 | `cross` | Canonical (`4b098563-...`) | 5x5 cross of mines | `" 2*2 ", "25*52", ...` | `Should -BeExactly $want` |
| 12 | `large minefield` | Canonical (`04a260f1-...`) | 6x6 complex field | 6x6 annotated field | `Should -BeExactly $want` |
| 13 | `annotate 9` | Track-specific | 5x5 with two distant mines | 5x5 independently annotated zones | `Should -BeExactly $want` |
| 14 | `Invalid character in minefield` | Track-specific (parameter check) | `@("X  * ")` | Exception thrown | `Should -Throw` |

---

## 2-Generation Round Trip & Timestamp Normalization

When regenerating test files, generators may inject a build/generation timestamp in the header comment:

```powershell
# Generated: 2026-11-30T10:00:00Z
```

To establish reproducible test generation:
1. Two separate generations are executed into isolated temporary directories (`dir1` and `dir2`) with distinct timestamps.
2. The `# Generated: <timestamp>` lines are normalized to `# Generated: <NORMALIZED_TIMESTAMP>` using regular expression substitution (`r"^# Generated: .*$"`).
3. The remaining test code, `BeforeAll`, `Describe`, and all 14 `It` blocks are compared byte-for-byte.
4. The check asserts that both normalized test files are identical and that no test case from `Minesweeper.tests.ps1` is omitted.
