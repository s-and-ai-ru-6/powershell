# Hints

## PowerShell Class Methods and Explicit `return`

In this exercise, `Node` stores scalar properties (`[Object] $Value`, `[Node] $Prev`, `[Node] $Next`) and `LinkedList` exposes `class` methods (`Push`, `Pop`, `Unshift`, `Shift`, `Delete`). Unlike standalone PowerShell `function` blocks, PowerShell `class` methods **do not use pipeline enumeration or implicit output**:

- Every non-void `class` method (such as `[object] Pop()` and `[object] Shift()`) requires an explicit `return <value>` statement.
- Any method declared without a return type (like the starter `Pop()` in `LinkedList.ps1`) is implicitly `[void]` and silently discards uncaptured expressions.

### Micro-Example 1: Explicit `return` in a Typed Class Method

```powershell
class SampleNode {
    [object] $Value
    SampleNode([object] $v) { $this.Value = $v }
    [object] PeekValue() {
        $result = $this.Value
        return $result
    }
}
[SampleNode]::new(7).PeekValue()
```

Expected output:

```text
7
```

### Micro-Example 2: Pitfall — Omitting `return` / Return Type in a Class Method

```powershell
class PitfallNode {
    [object] $Value
    PitfallNode([object] $v) { $this.Value = $v }
    PeekValue() {
        $this.Value
    }
}
$null -eq [PitfallNode]::new(7).PeekValue()
```

Expected output:

```text
True
```

**Why the outcomes differ**: In `PitfallNode`, `PeekValue()` has no declared return type, so PowerShell treats it as `[void]`; evaluating `$this.Value` does **not** emit `7` to the pipeline, and the caller receives `$null`. In `LinkedList.ps1`, `Pop()` and `Shift()` start without a return type—if you write `$data` without changing the signature to `[object] Pop()` and adding `return $data`, tests such as `pop gets element from the list` will receive `$null` instead of `7`. Conversely, `[void]` methods (`Push`, `Unshift`, `Delete`) and constructors (`Node`, `LinkedList`) do not return values.

## Language Reference

- [about_Classes_Methods (Microsoft Learn)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_classes_methods)
- [about_Return (Microsoft Learn)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_return)
