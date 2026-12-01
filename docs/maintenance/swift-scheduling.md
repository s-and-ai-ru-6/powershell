# Maintenance Notes: `swift-scheduling`

## Mutation-Driven Regression (`Now`)

- **Reference file:** `exercises/practice/swift-scheduling/.meta/SwiftScheduling.example.ps1`
- **Mutant tested (in scratch copy):** Changed `Now($Date)` from `$Date.AddHours(2)` to `$Date.AddHours(1)`.
- **Rejecting test case:**
  - **Test ID:** `1d0e6e72-f370-408c-bc64-5dafa9c6da73`
  - **Test name:** `SwiftScheduling test cases.NOW translates to two hours later`
- **Minimal diagnostic input:**
  - `MeetingStart`: `2000-01-01T00:00:00`
  - `Description`: `"NOW"`
  - **Expected:** `2000-01-01T02:00:00`
  - **Mutant actual:** `2000-01-01T01:00:00`
- **Result:** All 17 enabled Pester tests pass against the reference implementation; the mutant fails only `NOW translates to two hours later` (1 failed, 16 passed).
