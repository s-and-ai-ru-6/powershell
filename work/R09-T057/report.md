# R09-T057 Verification Report

## Tool Versions
- Python: `3.9.6`
- PowerShell (`pwsh`): `7.7.0`
- Pester: `6.2.0`

## Summary
- Reference (`.meta/ResistorColorDuo.example.ps1`): 7/7 passed, 0 failed
- Learner stub (`ResistorColorDuo.ps1`): verified unsolved (`throw "Please implement this function"`)
- Published hint: `exercises/practice/resistor-color-duo/.docs/hints.md`

## Pester Cases
| Test Case | Input | Expected | Passed |
|---|---|---|---|
| `Test Get-ColorCodeValue.Brown and blac` | `['brown', 'black']` | `10` | `True` |
| `Test Get-ColorCodeValue.Blue and grey` | `['blue', 'grey']` | `68` | `True` |
| `Test Get-ColorCodeValue.Yellow and violet` | `['yellow', 'violet']` | `47` | `True` |
| `Test Get-ColorCodeValue.White and red` | `['white', 'red']` | `92` | `True` |
| `Test Get-ColorCodeValue.Orange and orange` | `['orange', 'orange']` | `33` | `True` |
| `Test Get-ColorCodeValue.Ignore extra colors` | `['green', 'brown', 'orange']` | `51` | `True` |
| `Test Get-ColorCodeValue.Black and brown, one-digit` | `['black', 'brown']` | `1` | `True` |

## Micro-Examples (Explicit `return` vs Leaked Output)
| Snippet | Input | Expected | Actual | Type |
|---|---|---|---|---|
| `Get-TwoDigitPair` | `Tens=1, Ones=5` | `15` (scalar) | `15` | `System.Int32` |
| `Get-TwoDigitPairWithLeak` | `Tens=1, Ones=5` | `[10, 15]` (array) | `[10, 15]` | `System.Object[]` |
