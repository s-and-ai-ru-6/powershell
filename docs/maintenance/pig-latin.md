# Pig Latin Maintenance Guide

## Reference Cost & Complexity Study (`R09-T055`)

- **Exercise:** `exercises/practice/pig-latin`
- **Reference Implementation:** `exercises/practice/pig-latin/.meta/PigLatin.example.ps1`
- **Suite Baseline:** 23/23 Pester tests pass (`Describe "PigLatin test cases"`), including `"word beginning with ..."` cases and `"a whole phrase"`.
- **Automated Check:** `python3 work/R09-T055/check.py`

### Input Size Definition

The exercise domain accepts a single lowercase word or a space-separated phrase of lowercase English words (`"phrases are translated -> a whole phrase"`). We define input size by:
- $W$: number of space-separated words in `-Text`
- $N$: total character length of `-Text` ($N = \sum_{i=1}^{W} L_i + (W - 1)$)

Because each word has bounded length in normal phrases, $N = \Theta(W)$.

### Cost Analysis (Algorithm Work vs. Startup/JIT Overhead)

1. **Process startup & script load (excluded from algorithm timings):** Launching `pwsh -NoProfile -Command "exit 0"` had a measured median cost of **149.15 ms** (5 repetitions), which is ~21x larger than translating 1,000 words in-process.
2. **Splitting (`$Text -split " "`):** Scans the $N$-character string once and allocates $W$ word substrings in $O(N)$ time and $O(N)$ space.
3. **Per-word regex translation (`ForEach-Object` + `-match`):** Evaluates the anchored pattern `^(x(?!r)|y(?!t)|[^aeiouqxy]*(?:qu?)?)(.+)$` once per word. On valid alphabetic words, the negated character class `[^aeiouqxy]*` is anchored at `^` and stops at the first vowel/`q`/`x`/`y`, avoiding catastrophic backtracking and running in $O(L_i)$ time per word plus constant PowerShell pipeline dispatch overhead per word.
4. **Joining (`$translated -join " "`):** Concatenates all $W$ translated strings in $O(N + 2W)$ time.

Overall time and auxiliary space complexity are **$O(N)$** (equivalently $O(W \cdot \bar{L})$).

### Measured Scaling (Warm In-Process, Correctness Verified Before Timing)

Each benchmark input cycles 10 specification-valid words covering all four rules (`apple pig square rhythm yellow xray yttria quick fast run`). Correctness against the expected Pig Latin phrase was asserted before any timer started, and each size was measured across **7 repetitions** in a warm `pwsh` 7.7.0 session using `[System.Diagnostics.Stopwatch]`:

| Word Count ($W$) | Character Length ($N$) | Repetitions | Min (ms) | Median (ms) | Max (ms) | Median Cost / Word ($\mu\text{s}$) |
| --- | --- | --- | --- | --- | --- | --- |
| `50` | `289` | `7` | `0.3595` | `0.4240` | `3.6502` | `8.480` |
| `250` | `1449` | `7` | `1.6250` | `1.7038` | `2.5713` | `6.815` |
| `1000` | `5799` | `7` | `6.7714` | `7.0942` | `7.3802` | `7.094` |

*(Cold `pwsh -NoProfile` startup baseline measured separately over 5 runs: median **149.15 ms**.)*

### Limits of the Conclusion

- Measurements reflect valid space-separated lowercase words per the exercise specification (`PigLatin.tests.ps1` / `.docs/instructions.md`); punctuation, uppercase normalization, empty strings, or multiple consecutive spaces are outside the tested input domain.
- At small $W$ (`50`), PowerShell pipeline/scriptblock dispatch and JIT/GC jitter (`max = 3.6502 ms`) slightly raise per-word median cost (`8.480 us/word`) compared to larger phrases (`6.815–7.094 us/word` at `W = 250–1000`).
- This study characterizes the existing reference implementation only; no alternative implementation speedup is claimed without separate head-to-head measurements.
