# Instructions

Convert a sequence of digits in one base, representing a number, into a sequence of digits in another base, representing the same number.

~~~~exercism/note
Try to implement the conversion yourself.
Do not use something else to perform the conversion for you.
~~~~

## About [Positional Notation][positional-notation]

In positional notation, a number in base **b** can be understood as a linear combination of powers of **b**.

The number 42, _in base 10_, means:

`(4 × 10¹) + (2 × 10⁰)`

The number 101010, _in base 2_, means:

`(1 × 2⁵) + (0 × 2⁴) + (1 × 2³) + (0 × 2²) + (1 × 2¹) + (0 × 2⁰)`

The number 1120, _in base 3_, means:

`(1 × 3³) + (1 × 3²) + (2 × 3¹) + (0 × 3⁰)`

_Yes. Those three numbers above are exactly the same. Congratulations!_

## Worked Examples from the Test Suite

In `All your base test cases` (`AllYourBase.tests.ps1`), each input digit sequence is evaluated using positional notation in `InputBase` and expressed as a minimal sequence of digits in `OutputBase`:

- **single bit one to decimal** (`Invoke-Rebase -Digits @(1) -InputBase 2 -OutputBase 10` -> `@(1)`):
  `(1 × 2⁰) = 1`, which in base 10 is `(1 × 10⁰)`, represented as `@(1)`.
- **binary to single decimal** (`Invoke-Rebase -Digits @(1,0,1) -InputBase 2 -OutputBase 10` -> `@(5)`):
  `(1 × 2²) + (0 × 2¹) + (1 × 2⁰) = 4 + 0 + 1 = 5`, which in base 10 is `(5 × 10⁰)`, represented as `@(5)`.

## Decision Table

| Input Condition | Example / Selected Input | Required Result |
| --- | --- | --- |
| `InputBase < 2` (checked first even if `OutputBase < 2`) | `-Digits @(1) -InputBase -2 -OutputBase -5` | Throws `"input base must be >= 2"` |
| `InputBase >= 2` and `OutputBase < 2` | `-Digits @(1) -InputBase 4 -OutputBase 1` | Throws `"output base must be >= 2"` |
| `InputBase >= 2`, `OutputBase >= 2`, and any digit `< 0` or `>= InputBase` | `-Digits @(1, 0, 2, 1, 0, 1) -InputBase 2 -OutputBase 10` | Throws `"all digits must satisfy 0 <= digit < input base"` |
| Valid bases, single bit `1` in base 2 to base 10 (`single bit one to decimal`) | `-Digits @(1) -InputBase 2 -OutputBase 10` | Returns `@(1)` |
| Valid bases, binary `1,0,1` to base 10 (`binary to single decimal`) | `-Digits @(1, 0, 1) -InputBase 2 -OutputBase 10` | Returns `@(5)` |
| Valid bases, empty or all-zero digits | `-Digits @() -InputBase 2 -OutputBase 10` | Returns `@(0)` |
| Valid bases, non-zero value with leading zeros | `-Digits @(0, 6, 0) -InputBase 7 -OutputBase 10` | Returns `@(4, 2)` (no leading zeros) |

## Unspecified Behavior (Outside the Exercise Contract)

The exercise specification and test suite do not define behavior for inputs outside the contract above—such as `null` arguments, non-integer or floating-point values, or numbers exceeding standard numeric precision. No additional exception messages, implicit type coercions, or error-check orderings are imposed beyond what the specification and tests require.

[positional-notation]: https://en.wikipedia.org/wiki/Positional_notation
