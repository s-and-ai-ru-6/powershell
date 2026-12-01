# Maintenance Notes: `wordy`

## Reference Complexity Study

- **Reference file:** `exercises/practice/wordy/.meta/Wordy.example.ps1`
- **Input size definition:** Number of parsed tokens $n = 2k + 1$ in the question (where $k$ is the number of binary operations).
- **Asymptotic cost:** $O(n)$ time and $O(n)$ space: `Get-Answer` runs two regex `-replace` passes and a `-split`, `ValidateStack` scans all $n$ tokens once, and `ProcessStack` evaluates the $n$ tokens in a single left-to-right pass.

## Measurements

All timings were measured inside a single warmed-up `pwsh` 7.5.2 session using `[System.Diagnostics.Stopwatch]` after asserting correctness, separating algorithm work from `pwsh` process-startup and script-parsing time (7 repetitions per size):

| Input tokens ($n$) | Operations ($k$) | Sample input | Median (ms) |
| ---: | ---: | :--- | ---: |
| 1 | 0 | `What is 5?` | 0.0844 |
| 11 | 5 | `What is 1 plus 1 ...?` (5 ops) | 0.1039 |
| 51 | 25 | `What is 1 plus 1 ...?` (25 ops) | 0.1452 |

## Limit of Conclusion

At small $n$ ($\le 51$ tokens), per-call PowerShell interpreter and regex dispatch overhead is comparable to the linear loop work, so doubling $n$ increases runtime sub-linearly; true linear scaling dominates only at larger token counts, and `Get-Answer` evaluates strictly left-to-right without operator precedence.
