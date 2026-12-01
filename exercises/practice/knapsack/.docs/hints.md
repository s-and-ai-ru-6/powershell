# Hints

## PowerShell Representation

In `Knapsack.ps1`, `Get-MaximumValue` takes:

- `-MaxWeight` (`[int]`): maximum total weight the knapsack can hold.
- `-Items` (`[object[]]`): an array of `[PSCustomObject]` values, each exposing `Weight` and `Value` properties (for example, `[PSCustomObject]@{Weight = 100; Value = 1}`), or `@()` when no items are present.
- Return value: a single `[int]` representing the maximum total value achievable without exceeding `-MaxWeight` (taking each item at most once).

Note that `Knapsack.tests.ps1` checks results with `Should -BeExactly`, so return a single integer rather than an array or object.

## Walkthrough of Contract Edge Cases (`Knapsack test cases`)

- **`no items`**: `-MaxWeight 100 -Items @()` -> **`0`**
  Even with capacity `100`, there are zero items available (`$Items.Count -eq 0`). The only valid selection is the empty subset, whose combined value is `0`.
- **`one item, too heavy`**: `-MaxWeight 10 -Items @([PSCustomObject]@{Weight = 100; Value = 1})` -> **`0`**
  The single available item weighs `100`, which exceeds `MaxWeight` (`10`). Since taking it violates the capacity limit, the optimal valid selection is empty and yields `0`.

## Decision Table: Specified vs. Unspecified Behavior

| Condition / Case | Inputs (`MaxWeight`, `Items`) | Required Outcome | Contract Status |
| --- | --- | --- | --- |
| No items (`no items`) | `100`, `@()` | `0` | Specified (`tests.toml` / `Knapsack.tests.ps1`) |
| Single item exceeds capacity (`one item, too heavy`) | `10`, `@(@{Weight = 100; Value = 1})` | `0` | Specified (`tests.toml` / `Knapsack.tests.ps1`) |
| At least one subset fits (`Weight <= MaxWeight`, 0/1 choice) | `10`, 4-item `example knapsack` | `90` | Specified (`instructions.md` / `Knapsack.tests.ps1`) |
| Zero or negative item `Weight` / `Value`, or negative `MaxWeight` | — | Not defined | Outside contract (`instructions.md` guarantees strictly positive values) |
| Non-integer weights/values, `$null` items, or missing properties | — | Not defined | Outside contract (no coercion or error rule required by spec) |
| Subset tie-breaking or item ordering | — | Not defined | Outside contract (only scalar maximum value is returned) |
