# Hints

## Output Row Count and Boundary Indexing

When transposing text, each character position across the longest input line becomes one line in the output:

- If the input is empty (`""`), there are no output lines.
- Otherwise, if the longest input line has length $L$, the transposed output must have **exactly $L$ lines** (for column indices `0` through `L - 1`).

A common off-by-one bug is stopping the column loop one step early (for example, iterating `0` to `L - 2`, or mixing 0-based indices with an exclusive upper bound of `L - 1`). That drops the final row of the transposed result while still passing an empty-string check.

### Diagnostic Input

Test your implementation against a minimal non-empty input before larger matrices:

- Input: `"A"` -> Expected: `"A"` (1 output line; an off-by-one loop returns `""`)
- Input: `"A1"` -> Expected: `"A`n1"` (2 output lines; dropping the last column returns `"A"`)
