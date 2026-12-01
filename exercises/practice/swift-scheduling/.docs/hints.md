# Hints

## General

- Use `[DateTime]::AddHours()`, `[DateTime]::AddDays()`, and `[DateTime]::new(...)` to construct exact delivery timestamps without mutating the input `$MeetingStart`.

## Debugging `"NOW"` Offsets

A common mistake when implementing `"NOW"` is treating it as an immediate delivery (`+0` hours) or a single-hour offset (`+1` hour) instead of **two hours after the meeting started**.

- **Diagnostic input:** `Invoke-SwiftScheduling -MeetingStart ([DateTime]::new(2000, 1, 1, 0, 0, 0)) -Description "NOW"`
- **Expected output:** `2000-01-01T02:00:00` (exact 2-hour offset, preserving minutes and seconds).
- If your result is `2000-01-01T00:00:00` or `2000-01-01T01:00:00`, check the hour offset applied in your `"NOW"` handler.
