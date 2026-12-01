# List Operations Maintenance Notes

## Focused Reference Runner

Run the list-ops Pester suite against the maintained reference implementation
without changing the learner files:

```bash
python3 tools/course_checks/r09-t039.py
```

The runner reads the solution, test, and example paths from
`exercises/practice/list-ops/.meta/config.json`, copies the entire exercise
(including its metadata) to a temporary directory, substitutes the reference
only in that copy, and runs `Invoke-Pester -PassThru`. It reports the executed
test count and exits unsuccessfully if the suite is empty, any assertion fails,
or the PowerShell child process exits unsuccessfully. PowerShell 7 (`pwsh`) and
Pester are required.

The assignment evidence check also exercises failure paths and verifies that
the learner solution and test files remain unchanged:

```bash
python3 work/R09-T039/check.py
```

The maintained inputs are `ListOps.tests.ps1`, `.meta/tests.toml`, and
`.meta/ListOps.example.ps1`; the learner stub is `ListOps.ps1`. The named
regression cases are `ListOps test cases`, `empty lists`, and
`list to empty list`.
