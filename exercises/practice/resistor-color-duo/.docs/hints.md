# Hints

## General

- Map each color name (`"black"` through `"white"`) to its digit `0` through `9` (for example, using a hashtable), and read only the first two elements of `$Colors` (`$Colors[0]` and `$Colors[1]`) so extra bands are ignored.
- `Get-ColorCodeValue` must return a single integer scalar (for example, `10` for `@("brown", "black")` or `1` for `@("black", "brown")`), which the test suite verifies with `Should -BeExactly`.

## Explicit `return` Values in PowerShell

In the reference implementation, `Get-ColorCodeValue` assigns its intermediate lookups to variables (`$firstColor` and `$secondColor`) and then uses an **explicit `return` statement**:

```powershell
$firstColor = $colorCode[$Colors[0]]
$secondColor = $colorCode[$Colors[1]]

return $firstColor * 10 + $secondColor
```

In PowerShell, `return <expr>` emits `<expr>` to the success output stream and immediately exits the function. Because both intermediate lookups are captured in variables, only the single computed integer is emitted.

### Standalone Example (Clean Explicit `return`)

```powershell
function Get-TwoDigitPair {
    param([int]$Tens, [int]$Ones)
    $scaled = $Tens * 10
    return $scaled + $Ones
}

$result = Get-TwoDigitPair -Tens 1 -Ones 5
# $result is 15 (a single [int] scalar)
```

Here, `$scaled = $Tens * 10` captures the intermediate value, so `return $scaled + $Ones` outputs only `15`.

### Pitfall: Uncaptured Output Before `return`

Unlike languages such as C# or Python, **PowerShell does not discard earlier uncaptured expressions when `return` runs**. Every uncaptured expression evaluated before `return` is also emitted to the output stream, turning a scalar result into an array:

```powershell
function Get-TwoDigitPairWithLeak {
    param([int]$Tens, [int]$Ones)
    $Tens * 10
    return $Tens * 10 + $Ones
}

$result = Get-TwoDigitPairWithLeak -Tens 1 -Ones 5
# $result is @(10, 15) (an [object[]] array of 2 elements, not 15)
```

**Why the outcomes differ:** In `Get-TwoDigitPairWithLeak`, `$Tens * 10` is not assigned to a variable (or redirected to `$null` / `Out-Null`), so PowerShell writes `10` to the output stream first, and then `return $Tens * 10 + $Ones` writes `15` and exits. The caller receives `@(10, 15)` instead of `15`. In `ResistorColorDuo.tests.ps1`, `Should -BeExactly $want` checks both value and type, so any leaked expression before `return` causes the test to fail.
