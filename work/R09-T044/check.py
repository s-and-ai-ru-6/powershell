#!/usr/bin/env python3
"""Before/after behavioral equivalence and isolated Pester check for R09-T044 (zipper)."""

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
EXERCISE_REL = Path("exercises/practice/zipper")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = Path(__file__).resolve().parent / "results.json"
ANCHOR_CASES = ["data is retained", "left, right and value"]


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

    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t044_"))
    try:
        work_ex = tmp_root / "zipper"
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
            "[ordered]@{ name = $_.Name; expandedPath = $_.ExpandedPath; result = $_.Result } "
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


def trace_from_tree_and_api(impl_text: str) -> dict[str, Any]:
    """Trace named anchor cases and collect public class method signatures in an isolated temp file."""
    pwsh = shutil.which("pwsh")
    assert pwsh is not None
    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t044_trace_"))
    try:
        impl_file = tmp_root / "Zipper.ps1"
        impl_file.write_text(impl_text, encoding="utf-8")
        ps_script = (
            ". '" + str(impl_file).replace("'", "''") + "'; "
            "$tree = [Tree]::new(1, [Tree]::new(2, $null, [Tree]::new(3, $null, $null)), [Tree]::new(4, $null, $null)); "
            "$z = [Zipper]::FromTree($tree); "
            "$retained = $z.ToTree().Equals($tree); "
            "$leftRightVal = $z.GoLeft().GoRight().GetValue(); "
            "$api = @([Zipper].GetMethods([System.Reflection.BindingFlags]'Public,Instance,Static,DeclaredOnly') | "
            "Sort-Object Name | ForEach-Object { $_.ToString() }); "
            "$out = [ordered]@{ "
            "zipperType = $z.GetType().Name; "
            "dataRetained = $retained; "
            "leftRightValue = $leftRightVal; "
            "leftRightValueType = $leftRightVal.GetType().FullName; "
            "zipperPublicMethods = $api "
            "}; "
            "Write-Output ($out | ConvertTo-Json -Depth 4 -Compress)"
        )
        proc = subprocess.run([pwsh, "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Trace failed: {proc.stderr}")
        return json.loads(proc.stdout.strip())
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def get_baseline_example() -> str:
    proc = subprocess.run(
        ["git", "show", f"main:{EXERCISE_REL}/.meta/Zipper.example.ps1"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Unable to read baseline Zipper.example.ps1 from main: {proc.stderr}")
    return proc.stdout


def main() -> int:
    cfg_paths = load_config_paths(EXERCISE_DIR)
    sol_before = sha256_file(cfg_paths["solution"])
    test_before = sha256_file(cfg_paths["test"])
    stub_unsolved = 'Throw "Please implement this function"' in cfg_paths["solution"].read_text(encoding="utf-8")

    before_text = get_baseline_example()
    after_text = cfg_paths["example"].read_text(encoding="utf-8")

    before_pester = run_pester_in_copy(solution_override_text=before_text)
    after_pester = run_pester_in_copy(use_example=True)

    before_trace = trace_from_tree_and_api(before_text)
    after_trace = trace_from_tree_and_api(after_text)

    # Failure-mode checks
    stub_pester = run_pester_in_copy(use_example=False)
    zero_pester = run_pester_in_copy(
        use_example=True,
        test_override_text='BeforeAll { . "./Zipper.ps1" }\nDescribe "Empty" { }\n',
    )
    bad_ref = after_text.replace("return $this.Value", "return -999")
    fail_pester = run_pester_in_copy(solution_override_text=bad_ref)
    syntax_err_pester = run_pester_in_copy(solution_override_text="Class Zipper { broken \n")

    sol_after = sha256_file(cfg_paths["solution"])
    test_after = sha256_file(cfg_paths["test"])
    hashes_unchanged = sol_before == sol_after and test_before == test_after

    after_map = {t["name"]: t["result"] for t in after_pester.get("tests", [])}
    anchors_passed = all(after_map.get(c) == "Passed" for c in ANCHOR_CASES)

    assertions = {
        "stub_unsolved": stub_unsolved,
        "hashes_unchanged": hashes_unchanged,
        "before_passed_all": (
            before_pester["returncode"] == 0
            and before_pester["total_count"] == 14
            and before_pester["failed_count"] == 0
        ),
        "after_passed_all": (
            after_pester["returncode"] == 0
            and after_pester["total_count"] == 14
            and after_pester["failed_count"] == 0
            and anchors_passed
        ),
        "before_after_outputs_and_api_match": (
            before_trace == after_trace and before_pester.get("tests") == after_pester.get("tests")
        ),
        "stub_fails_tests": stub_pester["returncode"] != 0 and stub_pester["failed_count"] > 0,
        "zero_test_fails": zero_pester["returncode"] != 0 and zero_pester["total_count"] == 0,
        "assertion_failure_fails": fail_pester["returncode"] != 0 and fail_pester["failed_count"] > 0,
        "nonzero_child_exit_fails": syntax_err_pester["returncode"] != 0,
    }

    exit_code = 0 if all(assertions.values()) else 1

    evidence = {
        "task_id": "R09-T044",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "Zipper.ps1": {"before": sol_before, "after": sol_after},
            "Zipper.tests.ps1": {"before": test_before, "after": test_after},
        },
        "anchor_cases": ANCHOR_CASES,
        "trace_before": before_trace,
        "trace_after": after_trace,
        "pester_before": before_pester,
        "pester_after": after_pester,
        "failure_mode_checks": {
            "learner_stub": {k: stub_pester[k] for k in ("returncode", "total_count", "failed_count")},
            "zero_test_run": {k: zero_pester[k] for k in ("returncode", "total_count", "failed_count")},
            "assertion_failure": {k: fail_pester[k] for k in ("returncode", "total_count", "failed_count")},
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
