# Transpose Maintenance Guide

## Mutation-Driven Regression Summary

- **Exercise:** `exercises/practice/transpose`
- **Task ID:** `R09-T053`
- **Reference Implementation:** `exercises/practice/transpose/.meta/Transpose.example.ps1`
- **Test Suite:** `exercises/practice/transpose/Transpose.tests.ps1` (13 Pester cases inside `Describe "Transpose test cases"`)
- **Automated Check:** `python3 work/R09-T053/check.py`

## Documented Mutant

In an isolated temporary copy of `Transpose.example.ps1`, line 34's loop upper bound was mutated by one (an off-by-one boundary error):

```diff
-    $transposed = for ($row = 0; $row -lt $rows; $row++) {
+    $transposed = for ($row = 0; $row -lt ($rows - 1); $row++) {
```

This keeps formatting, parameter binding, and empty-string handling intact, while dropping the final transposed output row whenever `$rows >= 1`.

## Rejecting Test Case and Minimal Input

| Check Target | Test ID / Input | Original Reference Output | Mutant Output | Outcome |
| --- | --- | --- | --- | --- |
| Empty input (`tests.toml`) | `404b7262-c050-4df0-a2a2-0cb06cd6a821` / `"empty string"` (`-Text ""`) | `""` (passes `Should -BeNullOrEmpty`) | `""` | Survives (both pass) |
| **Rejecting test case** (`tests.toml`) | **`a89ce8a3-c940-4703-a688-3ea39412fbcb` / `"two characters in a row"` (`-Text "A1"`)** | **`"A`n1"`** | **`"A"`** | **Rejected by suite** |
| Smallest spec-valid input | `-Text "A"` (1 row, 1 char) | `"A"` | `""` (empty) | Minimal diagnostic delta |

Across the full 13-test Pester suite (`Describe "Transpose test cases"`):
- **Original reference:** 13 passed, 0 failed (`exit 0`).
- **Mutated reference:** 1 passed (`"empty string"`), 12 failed (including `"two characters in a row"`).

## Expected Behavior

For any non-empty input whose longest line has $L$ characters, column indices `0 .. ($L - 1)` must all be emitted so the transposed string contains $L$ newline-separated rows (with shorter rows padded on the left with spaces and trailing padding trimmed on the right).
