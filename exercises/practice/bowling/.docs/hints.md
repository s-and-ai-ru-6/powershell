# Hints

## General

- Track both roll validity as pins arrive in `Roll($pins)` and frame boundaries so `Score()` can reject unstarted or incomplete games.

## Choosing a Representation

Two common designs solve `bowling` cleanly in PowerShell:

1. **Linked frame objects** (each `Frame` holds `Throws`, `Score`, and `Next`):
   - **When it is clearer:** Frame-level validation (such as 10th-frame bonus rules and preventing rolls after the 10th frame) stays encapsulated on the `Frame` object.
   - **Trade-off:** Allocates up to 10 `Frame` objects plus per-frame `[int[]]` arrays, and `Score()` must inspect `$frame.Next` and `$frame.Next.Next` for strike lookahead.
2. **Flat roll list with an index cursor** (`List[int]` of rolls + a `for ($frame = 1; $frame -le 10; $frame++)` cursor `$i`):
   - **When it is clearer:** Scoring is a single linear pass where a strike adds `10 + rolls[$i+1] + rolls[$i+2]` (`$i += 1`), a spare adds `10 + rolls[$i+2]` (`$i += 2`), and an open frame adds `rolls[$i] + rolls[$i+1]` (`$i += 2`).
   - **Trade-off:** Lower object overhead, but `Roll($pins)` must explicitly track frame number, roll-in-frame, and 10th-frame bonus state without a `Frame` object.

### Worked Example

For rolls `@(10, 5, 3, 0, ...)` (19 rolls total, remaining 16 rolls are `0`):

- **Frame 1** starts at index `0` (`10` = strike): score `10 + 5 + 3 = 18`, advance cursor by `1` to index `1`.
- **Frame 2** starts at index `1` (`5, 3` = open frame): score `5 + 3 = 8`, advance cursor by `2` to index `3`.
- **Frames 3–10** each score `0` (`2` rolls each).
- **Total:** `18 + 8 = 26`.
