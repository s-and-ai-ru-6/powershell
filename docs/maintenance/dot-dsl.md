# `dot-dsl` Reference Complexity & Cost Study

## Scope and Domain Input Size

This study analyzes the reference implementation in [`exercises/practice/dot-dsl/.meta/DotDsl.example.ps1`](../../exercises/practice/dot-dsl/.meta/DotDsl.example.ps1) against the behavioral baseline in [`exercises/practice/dot-dsl/DotDsl.tests.ps1`](../../exercises/practice/dot-dsl/DotDsl.tests.ps1) (note: `exercises/practice/dot-dsl/.meta/tests.toml` is absent in this exercise, so the 8 `It` blocks in `DotDsl.tests.ps1` define the full test suite, anchored on `DotDsl test cases`, `empty graph`, and `graph with one node`).

Input size $N$ is defined in domain terms as the number of graph items passed to `[Graph]::new([object[]] $Data)`:

$$N = n + e + a$$

where $n$ is the count of `[Node]` objects, $e$ is the count of `[Edge]` objects, and $a$ is the count of `[Attr]` objects.

### Supported Input Shapes & Component Cost

| Component / Path | Operation Count & Time Complexity | Notes |
|---|---|---|
| `Graph()` (default constructor) | 3 empty array assignments, $O(1)$ | Initializes `$Nodes`, `$Edges`, `$Attrs` to `@()`. |
| `Graph([object[]] $Data)` | $N$ loop iterations; $n + 2e + 3a$ `switch` type checks; $\frac{n(n-1)}{2} + \frac{e(e-1)}{2} + \frac{a(a-1)}{2}$ prior-element copies | Each `+=` on typed fixed-size `.NET` arrays (`[Node[]]`, `[Edge[]]`, `[Attr[]]`) allocates a new array of size $k+1$ and copies all $k$ prior elements: $\Theta(n^2 + e^2 + a^2) = O(N^2)$ worst-case. |
| `Graph("invalid")` (unknown item) | Stops on first non-matching item after 3 type checks and throws | Preserves `"Graph can only contain node, egde or attribute"` error contract. |
| `Node` / `Edge` constructors | $O(1)$ without attributes, $O(m)$ with attribute hashtable of $m$ keys | `Attr([hashtable] $attr)` merges $m$ keys via `$this.Data += $attr`. |
| `Attr.Equals($other)` | Two `Compare-Object` calls (`Keys`, `Values`) | Used by `Node.Equals`, `Edge.Equals`, and `Should -BeExactly`. |

## Measured Timings (Startup/Compilation vs. Algorithm Work)

Measurements were collected by `python3 work/R09-T035/check.py` (Python `3.9.6`, PowerShell `7.7.0-rc.1`, Pester `6.2.0` on macOS) in isolated temporary copies of `exercises/practice/dot-dsl`:

1. **Bare `pwsh` process startup** (5 runs, `pwsh -NoProfile -NonInteractive -Command ""`): median **`70.078 ms`** (range `69.492..72.567 ms`).
2. **Script parse & class compilation** (5 runs, `. ./DotDsl.ps1` inside `pwsh`): median **`3.054 ms`** (range `2.949..4.63 ms`).
3. **Algorithm execution (`[Graph]::new($items)`)** after one warm-up graph construction and after asserting expected `Nodes.Count`, `Edges.Count`, `Attrs.Count`, ordering, and invalid-input error behavior (7 repetitions per size, 60% `[Node]`, 30% `[Edge]`, 10% `[Attr]`):

| $N$ (items) | Nodes / Edges / Attrs | Switch Checks | Array Reallocations | Prior-Element Copies | Reps | Median (ms) | Range (ms) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 100 | 60 / 30 / 10 | 150 | 100 | 2,250 | 7 | `0.673` | `0.646..0.886` |
| 400 | 240 / 120 / 40 | 600 | 400 | 36,600 | 7 | `5.463` | `5.071..6.183` |
| 1600 | 960 / 480 / 160 | 2,400 | 1,600 | 588,000 | 7 | `64.153` | `20.784..102.363` |

### Observations

- At $N = 100$, `[Graph]::new($items)` takes `0.673 ms` median — roughly **100× smaller** than `pwsh` process startup (`70.078 ms`) and **4.5× smaller** than script/class compilation (`3.054 ms`). Process/compilation overhead therefore dominates any Pester run on small graphs unless separated explicitly.
- Scaling $N$ by $4\times$ ($100 \to 400 \to 1600$) scales prior-element array copies by $\approx 16\times$ ($2{,}250 \to 36{,}600 \to 588{,}000$) and increases median algorithm time from `0.673 ms` to `5.463 ms` ($\approx 8.1\times$) and `64.153 ms` ($\approx 11.7\times$), consistent with $O(N)$ `switch` script-block evaluation combined with $O(N^2)$ `+=` array copying.

## Limits of the Conclusion

- **Single environment**: Wall-clock numbers reflect one machine (macOS, PowerShell `7.7.0-rc.1`) and are sensitive to .NET JIT tier promotion and GC activity (notably at $N = 1600$, where samples ranged from `20.784 ms` to `102.363 ms` across the 7 repetitions).
- **Fixed element mix**: Benchmarks used a 60% / 30% / 10% split of `[Node]`, `[Edge]`, and `[Attr]`; a single-type input ($n = N$ nodes) increases prior-element copies by $\approx 2.2\times$ (to $N(N-1)/2$), while attributes with many keys shift work into `Attr` hashtable merging and `Attr.Equals`.
- **Scope**: Only `Graph([object[]] $Data)` construction cost was scaled across $N$; `Attr.Equals` (`Compare-Object`) scaling with large attribute dictionaries was not benchmarked separately.
- **No unmeasured speedup claim**: The reference implementation is kept functionally unchanged (only a complexity/invariant comment was added), and no alternative implementation speedup is claimed without separate benchmark measurements.

## Reproducing

```bash
python3 work/R09-T035/check.py
pwsh -NoProfile -File bin/run-tests.ps1
```
