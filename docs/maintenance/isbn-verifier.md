# `isbn-verifier` Exercise Maintenance Metadata

## File-Role Map (`exercises/practice/isbn-verifier`)

All maintained paths declared in [`exercises/practice/isbn-verifier/.meta/config.json`](../../exercises/practice/isbn-verifier/.meta/config.json) resolve inside `exercises/practice/isbn-verifier/` without parent traversal (`..`):

| Role / Artifact | Path | Source / Ownership | Purpose |
|---|---|---|---|
| Learner stub (`files.solution`) | `exercises/practice/isbn-verifier/IsbnVerifier.ps1` | Hand-maintained | Unsolved starter stub (`Test-Isbn` throws `"Please implement this function"`). |
| Test suite (`files.test`) | `exercises/practice/isbn-verifier/IsbnVerifier.tests.ps1` | Hand-maintained (21 Pester `It` cases) | Dot-sources `.\IsbnVerifier.ps1` and asserts `Describe "IsbnVerifierTests"`. |
| Reference solution (`files.example`) | `exercises/practice/isbn-verifier/.meta/IsbnVerifier.example.ps1` | Hand-maintained | Complete `Test-Isbn` reference implementation used by CI and verification checks. |
| Exercise metadata | `exercises/practice/isbn-verifier/.meta/config.json` | Hand-maintained | Declares `files.solution`, `files.test`, and `files.example` (plus optional `files.editor`). |
| Canonical test sync manifest | `exercises/practice/isbn-verifier/.meta/tests.toml` | **Auto-generated / synced via `configlet sync`** | Tracks the 21 canonical problem-specification UUIDs (`0caa3eac-...`, `19f76b53-...`, etc.). |
| Exercise instructions | `exercises/practice/isbn-verifier/.docs/instructions.md` | **Synced from problem-specifications** | Learner-facing ISBN-10 specification. |

## How the Runners Locate Files

1. **Track CI runner ([`bin/run-tests.ps1`](../../bin/run-tests.ps1))**:
   - Scans `exercises/practice/*` and copies `*.tests.ps1` (`IsbnVerifier.tests.ps1`) into an isolated temp directory.
   - Searches `.meta/` for `*.example.ps1` (`IsbnVerifier.example.ps1`), strips `"example."` from the filename to produce `IsbnVerifier.ps1` in the temp directory, and runs `Invoke-Pester $tmpDir.FullName -PassThru`.
   - `IsbnVerifier.tests.ps1` then loads `.\IsbnVerifier.ps1` in its `BeforeAll` block.

2. **Metadata-driven checker ([`tools/course_checks/r09-t038.py`](../../tools/course_checks/r09-t038.py))**:
   - Parses the `files` object in `exercises/practice/isbn-verifier/.meta/config.json` directly rather than guessing filenames.
   - Rejects absolute paths and `..` parent traversal, confirms every resolved path remains inside `exercises/practice/isbn-verifier/`, and asserts every declared file exists.

## Reproducible Validation Commands

```bash
python3 tools/course_checks/r09-t038.py
python3 work/R09-T038/check.py
pwsh -NoProfile -File bin/run-tests.ps1
```
