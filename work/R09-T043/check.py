#!/usr/bin/env python3
"""Mutation-driven regression check for R09-T043 (error-handling)."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/error-handling")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = Path(__file__).resolve().parent / "results.json"

ORIGINAL_LINE = '    Write-Error "Error: This is a non termination error"'
MUTANT_LINE = '    throw "Error: This is a non termination error"'
REJECTING_CASE = "non terminal error"
VALID_ANCHOR_CASE = "ValueErrorHandling : valid input"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_config_paths(ex_dir: Path) -> dict[str, Path]:
    cfg = json.loads((ex_dir / ".meta/config.json").read_text(encoding="utf-8"))
    files = cfg["files"]
    return {
        "solution": ex_dir / files["solution"][0],
        "test": ex_dir / files["test"][0],
        "example": ex_dir / files["example"][0],
    }


def get_tool_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {
        "python3": platform.python_version(),
        "pwsh": None,
        "pester": None,
    }
    pwsh = shutil.which("pwsh")
    if pwsh:
        proc = subprocess.run([pwsh, "--version"], capture_output=True, text=True)
        versions["pwsh"] = proc.stdout.strip() or proc.stderr.strip()
        pester_proc = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-Command",
                "(Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1).Version.ToString()",
            ],
            capture_output=True,
            text=True,
        )
        if pester_proc.returncode == 0 and pester_proc.stdout.strip():
            versions["pester"] = pester_proc.stdout.strip()
    return versions


def run_pester_in_copy(
    solution_override_text: str | None = None,
    use_example: bool = True,
    test_override_text: str | None = None,
) -> dict[str, Any]:
    """Copy exercise (including dotfiles) to a temp dir, substitute solution, and run Invoke-Pester -PassThru."""
    pwsh = shutil.which("pwsh")
    if not pwsh:
        return {"executed": False, "returncode": 127, "error": "pwsh not found"}

    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t043_"))
    try:
        work_ex = tmp_root / "error-handling"
        shutil.copytree(EXERCISE_DIR, work_ex)
        paths = load_config_paths(work_ex)

        if solution_override_text is not None:
            paths["solution"].write_text(solution_override_text, encoding="utf-8")
        elif use_example:
            shutil.copyfile(paths["example"], paths["solution"])

        if test_override_text is not None:
            paths["test"].write_text(test_override_text, encoding="utf-8")

        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$res = Invoke-Pester -Path '" + str(paths["test"]).replace("'", "''") + "' -PassThru; "
            "$tests = @($res.Tests | ForEach-Object { "
            "[ordered]@{ name = $_.Name; expandedPath = $_.ExpandedPath; result = $_.Result; error = if ($_.ErrorRecord) { $_.ErrorRecord[0].ToString() } else { $null } } "
            "}); "
            "$summary = [ordered]@{ "
            "totalCount = [int]$res.TotalCount; "
            "passedCount = [int]$res.PassedCount; "
            "failedCount = [int]$res.FailedCount; "
            "skippedCount = [int]$res.SkippedCount; "
            "tests = $tests "
            "}; "
            "Write-Output ('__PESTER_JSON__' + ($summary | ConvertTo-Json -Depth 5 -Compress)); "
            "if ($res.TotalCount -eq 0 -or $res.FailedCount -gt 0) { exit 1 }"
        )
        proc = subprocess.run(
            [pwsh, "-NoProfile", "-Command", ps_script],
            cwd=str(work_ex),
            capture_output=True,
            text=True,
        )
        parsed: dict[str, Any] = {}
        for line in proc.stdout.splitlines():
            if line.startswith("__PESTER_JSON__"):
                parsed = json.loads(line[len("__PESTER_JSON__") :])
                break

        return {
            "executed": True,
            "returncode": proc.returncode,
            "total_count": parsed.get("totalCount", 0),
            "passed_count": parsed.get("passedCount", 0),
            "failed_count": parsed.get("failedCount", 0),
            "skipped_count": parsed.get("skippedCount", 0),
            "tests": parsed.get("tests", []),
            "stderr": proc.stderr.strip(),
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def run_diagnostic_input(impl_text: str) -> dict[str, Any]:
    """Run the smallest diagnostic input (NonTerminationError with 0 args) against given implementation."""
    pwsh = shutil.which("pwsh")
    assert pwsh is not None
    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t043_diag_"))
    try:
        impl_file = tmp_root / "ErrorHandling.ps1"
        impl_file.write_text(impl_text, encoding="utf-8")
        ps_script = (
            ". '" + str(impl_file).replace("'", "''") + "'; "
            "$Error.Clear(); "
            "$ErrorActionPreference = 'SilentlyContinue'; "
            "try { "
            "  NonTerminationError; "
            "  $out = [ordered]@{ terminated = $false; errorCount = $Error.Count; firstMessage = if ($Error.Count -gt 0) { $Error[0].Exception.Message } else { $null } }; "
            "} catch { "
            "  $out = [ordered]@{ terminated = $true; errorCount = $Error.Count; caughtMessage = $_.Exception.Message }; "
            "}; "
            "Write-Output ($out | ConvertTo-Json -Compress)"
        )
        proc = subprocess.run([pwsh, "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
        return json.loads(proc.stdout.strip())
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main() -> int:
    cfg_paths = load_config_paths(EXERCISE_DIR)
    sol_before = sha256_file(cfg_paths["solution"])
    test_before = sha256_file(cfg_paths["test"])
    stub_text = cfg_paths["solution"].read_text(encoding="utf-8")
    stub_unsolved = 'Throw "Please implement this function"' in stub_text

    example_text = cfg_paths["example"].read_text(encoding="utf-8")
    if ORIGINAL_LINE not in example_text:
        raise RuntimeError(f"Expected original line not found in {cfg_paths['example']}")
    mutant_text = example_text.replace(ORIGINAL_LINE, MUTANT_LINE, 1)

    # 1. Original reference run
    orig_pester = run_pester_in_copy(use_example=True)
    orig_diag = run_diagnostic_input(example_text)

    # 2. Mutated reference run
    mutant_pester = run_pester_in_copy(solution_override_text=mutant_text)
    mutant_diag = run_diagnostic_input(mutant_text)

    # 3. Learner stub check
    stub_pester = run_pester_in_copy(use_example=False)

    # 4. Zero-test run check
    zero_pester = run_pester_in_copy(
        use_example=True,
        test_override_text='BeforeAll { . "./ErrorHandling.ps1" }\nDescribe "Empty" { }\n',
    )

    # 5. Non-zero child exit (syntax error) check
    syntax_err_pester = run_pester_in_copy(solution_override_text="Function NonTerminationError { throw 'broken' \n")

    sol_after = sha256_file(cfg_paths["solution"])
    test_after = sha256_file(cfg_paths["test"])
    hashes_unchanged = sol_before == sol_after and test_before == test_after

    mutant_test_map = {t["name"]: t["result"] for t in mutant_pester.get("tests", [])}
    orig_test_map = {t["name"]: t["result"] for t in orig_pester.get("tests", [])}

    assertions = {
        "stub_unsolved": stub_unsolved,
        "hashes_unchanged": hashes_unchanged,
        "original_passed_all": (
            orig_pester["returncode"] == 0
            and orig_pester["total_count"] == 6
            and orig_pester["passed_count"] == 6
            and orig_pester["failed_count"] == 0
            and orig_test_map.get(REJECTING_CASE) == "Passed"
            and orig_test_map.get(VALID_ANCHOR_CASE) == "Passed"
        ),
        "mutant_rejected_at_named_case": (
            mutant_pester["returncode"] != 0
            and mutant_pester["total_count"] == 6
            and mutant_pester["failed_count"] == 1
            and mutant_test_map.get(REJECTING_CASE) == "Failed"
            and mutant_test_map.get(VALID_ANCHOR_CASE) == "Passed"
        ),
        "diagnostic_distinguishes_mutant": (
            orig_diag.get("terminated") is False
            and orig_diag.get("errorCount", 0) > 0
            and mutant_diag.get("terminated") is True
        ),
        "stub_fails_tests": stub_pester["returncode"] != 0 and stub_pester["failed_count"] > 0,
        "zero_test_fails": zero_pester["returncode"] != 0 and zero_pester["total_count"] == 0,
        "child_error_fails": syntax_err_pester["returncode"] != 0,
    }

    all_ok = all(assertions.values())
    exit_code = 0 if all_ok else 1

    evidence = {
        "task_id": "R09-T043",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "ErrorHandling.ps1": {"before": sol_before, "after": sol_after},
            "ErrorHandling.tests.ps1": {"before": test_before, "after": test_after},
        },
        "mutation": {
            "function": "NonTerminationError",
            "original": ORIGINAL_LINE.strip(),
            "mutant": MUTANT_LINE.strip(),
            "rejecting_test_id": REJECTING_CASE,
            "smallest_input": "NonTerminationError (0 args) under $ErrorActionPreference = 'SilentlyContinue'",
        },
        "diagnostic_comparison": {
            "original": orig_diag,
            "mutant": mutant_diag,
        },
        "original_run": orig_pester,
        "mutant_run": mutant_pester,
        "failure_mode_checks": {
            "learner_stub": {k: stub_pester[k] for k in ("returncode", "total_count", "failed_count")},
            "zero_test_run": {k: zero_pester[k] for k in ("returncode", "total_count", "failed_count")},
            "nonzero_child_exit": {k: syntax_err_pester[k] for k in ("returncode", "total_count", "failed_count")},
        },
        "assertions": assertions,
        "exit_code": exit_code,
    }

    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
