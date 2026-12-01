# Hints

## PowerShell Pipeline Enumeration & Scalar vs. Array Results

In PowerShell, outputting an array directly from a function (for example `$saddlePoints`) **enumerates** its elements into the pipeline:

- `0` elements become `$null` (no output).
- `1` element is unrolled into a **scalar** value rather than a 1-element array.
- `2+` elements arrive as an array.

### Micro-example

```powershell
function Get-SingleItem {
    $items = @('only-one')
    $items
}
(Get-SingleItem) -is [array]   # False (String)

function Get-PreservedArray {
    $items = @('only-one')
    ,$items
}
(Get-PreservedArray) -is [array] # True (Count: 1)
```

### Exercise Pitfall

- **Single-row matrices:** Passing `@( @(2, 5, 3, 5) )` unwraps the outer array into a 1D `[int[]]` instead of `[int[][]]`. Use the unary comma `@( ,@(2, 5, 3, 5) )` so PowerShell preserves the single row.
- **Empty or single-point results:** Guard `.Count` checks on `$Matrix` (or wrap results with `@(...)` when indexing), because a 0-element or 1-element pipeline result is unrolled when passed downstream.

Reference: [about_Arrays](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_arrays).
