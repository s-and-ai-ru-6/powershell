# Series Exercise Maintenance

## Exercise File Layout and `config.json` Metadata

The authoritative file manifest for this exercise is [`exercises/practice/series/.meta/config.json`](config.json). Its `files` object declares each role explicitly:

- **Learner stub (`files.solution`)**: `exercises/practice/series/Series.ps1` (relative path `Series.ps1`). Contains the `Get-Slices` function stub with `Throw "Please implement this function"` and must remain unsolved in the repository.
- **Test suite (`files.test`)**: `exercises/practice/series/Series.tests.ps1` (relative path `Series.tests.ps1`). Contains the Pester `Describe "Test Get-Slices"` suite.
- **Reference solution (`files.example`)**: `exercises/practice/series/.meta/Series.example.ps1` (relative path `.meta/Series.example.ps1`). Contains the maintained reference implementation of `Get-Slices`.
- **Editor files (`files.editor`)**: Optional array of additional files shown in the editor; currently omitted for `series`.

### Path Validation Rules

Tools that consume `exercises/practice/series/.meta/config.json` should parse the `files` object (`solution`, `test`, `example`, and optional `editor`) directly rather than guessing filenames:

1. Every declared path must be a relative path (no absolute paths).
2. Parent directory traversal (`..` path segments) must be rejected.
3. After resolving against `exercises/practice/series`, every path must remain inside `exercises/practice/series`.
4. Every declared file must exist on disk.

## How the Repository Test Runner Finds Files

The track test runner [`bin/run-tests.ps1`](../../../bin/run-tests.ps1) does not parse `.meta/config.json`. Instead, for each exercise directory under `exercises/practice/`:

1. It creates a temporary directory under `[System.IO.Path]::GetTempPath()` named after the exercise (`series`).
2. It searches the exercise directory recursively for `*.tests.ps1` (`Get-ChildItem $exercise.FullName -Recurse -Include *.tests.ps1`), which matches `exercises/practice/series/Series.tests.ps1`, and copies it to the temporary directory.
3. It searches `.meta/` recursively for `*.example.ps1` (`Get-ChildItem "$($exercise.FullName)/.meta/" -Recurse -Include *.example.ps1`), which matches `exercises/practice/series/.meta/Series.example.ps1`.
4. It copies the example file into the temporary directory while stripping `"example."` from the filename (`Series.example.ps1` becomes `Series.ps1`), so `Series.tests.ps1` dot-sources `./Series.ps1` against the reference implementation without modifying the working tree.
5. It runs `Invoke-Pester $tmpDir.FullName -PassThru` inside the temporary directory and fails if `TotalCount -eq 0` or `FailedCount -ne 0`.

## Generated vs. Hand-Authored Artifacts

- **Generated / synced by `configlet sync`**:
  - [`exercises/practice/series/.meta/tests.toml`](tests.toml) — Auto-generated test-case manifest from `problem-specifications` (carries the `# This is an auto-generated file.` header).
  - [`exercises/practice/series/.docs/instructions.md`](../.docs/instructions.md) — Exercise problem description synced from `problem-specifications`.
- **Maintained exercise files**:
  - [`exercises/practice/series/.meta/config.json`](config.json) — Exercise metadata and `files` manifest.
  - [`exercises/practice/series/Series.ps1`](../Series.ps1) — Learner stub.
  - [`exercises/practice/series/.meta/Series.example.ps1`](Series.example.ps1) — Maintained reference solution.
  - [`exercises/practice/series/Series.tests.ps1`](../Series.tests.ps1) — Pester test suite.
  - [`exercises/practice/series/.meta/maintenance.md`](maintenance.md) — This maintenance document.
- **Task-local verification artifacts**:
  - `work/R09-T058/` (`check.py`, `results.json`, `report.md`) — Local verification harness and generated run evidence for task `R09-T058`; excluded from later upstream branches.
