# Hints

## General

- Normalize case first (for example, with `.ToLowerInvariant()` or `.ToLower()`) so `'A'` and `'a'` count as the same letter.
- Non-letter characters such as spaces, underscores, digits, and punctuation must be ignored.
- Checking that a string has 26 distinct characters is **not** enough on its own: `"abcdefghijklm ABCDEFGHIJKLM"` has 26 distinct characters (including the space and uppercase letters) yet only covers `a` through `m`.

## Worked Example

Consider the test case `"abcdefghijklm ABCDEFGHIJKLM"`:

1. After lowercasing, the string is `"abcdefghijklm abcdefghijklm"`.
2. Only letters in `'a'..'z'` matter, and duplicates do not add new coverage.
3. The distinct letters present are `a` through `m` (13 letters), while `n` through `z` are missing, so the result must be `$false`.

Now consider `"Five quacking Zephyrs jolt my wax bed."`:

1. Lowercasing gives `"five quacking zephyrs jolt my wax bed."`.
2. Ignoring spaces and `.`, every letter from `a` to `z` appears at least once, so the result is `$true`.

## Comparing Two Approaches

1. **Sentence-scan accumulation** (iterate over characters of the sentence):
   - Walk each character in the lowercased sentence, filter to `[a-z]`, and record unseen letters until you have 26.
   - **Trade-off**: Scans the sentence in a single pass, which helps if the sentence is very long and you use an O(1) lookup structure (such as a `HashSet[char]`). However, using a plain PowerShell array with `-notcontains` and `+=` reallocates the array and linearly scans seen letters on each new character, plus allocates a character array via `.ToCharArray()`.

2. **Alphabet-driven check** (iterate over `'a'..'z'`):
   - Loop over the 26 ASCII lowercase letters (`97..122` cast to `[char]`) and check whether `.IndexOf($letter)` is non-negative; return `$false` immediately on the first missing letter.
   - **Trade-off**: Often clearer to read because it directly states the pangram contract ("every letter `a`–`z` appears at least once"), avoids allocating a character array or a seen-letters collection, and exits immediately on empty or early-missing inputs (such as `""`). Its extra work is that in the worst case (a true pangram or a sentence missing only `'z'`), it scans the lowercased string up to 26 times instead of once.
