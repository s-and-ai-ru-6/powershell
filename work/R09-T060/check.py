#!/usr/bin/env python3
"""Verification script for R09-T060 (all-your-base).

Copies exercises/practice/all-your-base (including dotfiles) to a temporary
directory, substitutes the reference implementation from .meta/config.json
only in that copy, runs Invoke-Pester -PassThru, verifies named cases and
counts, and records inputs, expected vs actual results, and tool versions
in work/R09-T060/results.json.
"""

from __future__ import annotations

import json
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile


def run_cmd(cmd: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def main() -> int:
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "all-your-base"
    config_path = exercise_dir / ".meta" / "config.json"
    work_dir = repo_root / "work" / "R09-T060"
    work_dir.mkdir(parents=True, exist_ok=True)

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]

    stub_text = (exercise_dir / solution_rel).read_text(encoding="utf-8")
    if 'Throw "Please implement this function"' not in stub_text:
        print(
            f"FAIL: Learner stub {solution_rel} appears modified.",
            file=sys.stderr,
        )
        return 1

    named_cases = [
        {
            "describe": "All your base test cases",
            "name": "single bit one to decimal",
            "inputs": {"Digits": [1], "InputBase": 2, "OutputBase": 10},
            "expected": [1],
        },
        {
            "describe": "All your base test cases",
            "name": "binary to single decimal",
            "inputs": {"Digits": [1, 0, 1], "InputBase": 2, "OutputBase": 10},
            "expected": [5],
        },
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_exercise = pathlib.Path(tmp) / "all-your-base"
        # shutil.copytree copies all files and directories, including dotfiles.
        shutil.copytree(exercise_dir, tmp_exercise)

        # Substitute the reference solution only in the temporary copy.
        shutil.copy2(tmp_exercise / example_rel, tmp_exercise / solution_rel)

        ps_script = f"""
$ErrorActionPreference = 'Stop'
$pesterModule = Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1
$pesterVersion = if ($pesterModule) {{ $pesterModule.Version.ToString() }} else {{ 'unknown' }}

$res = Invoke-Pester -Path './{test_rel}' -PassThru
if ($null -eq $res) {{
    Write-Error 'Invoke-Pester -PassThru returned null'
    exit 1
}}

. './{solution_rel}'
$case1 = @(Invoke-Rebase -Digits @(1) -InputBase 2 -OutputBase 10)
$case2 = @(Invoke-Rebase -Digits @(1, 0, 1) -InputBase 2 -OutputBase 10)

$payload = [ordered]@{{
    pwsh_version   = $PSVersionTable.PSVersion.ToString()
    pester_version = $pesterVersion
    total_count    = [int]$res.TotalCount
    passed_count   = [int]$res.PassedCount
    failed_count   = [int]$res.FailedCount
    skipped_count  = [int]$res.SkippedCount
    named_cases    = @(
        [ordered]@{{ name = 'single bit one to decimal'; actual = $case1 }},
        [ordered]@{{ name = 'binary to single decimal'; actual = $case2 }}
    )
}}
$payload | ConvertTo-Json -Depth 5
"""
        proc = run_cmd(["pwsh", "-NoProfile", "-Command", ps_script], cwd=tmp_exercise)
        if proc.returncode != 0:
            print(
                f"FAIL: pwsh exited with non-zero status {proc.returncode}",
                file=sys.stderr,
            )
            if proc.stdout:
                print(proc.stdout, file=sys.stderr)
            if proc.stderr:
                print(proc.stderr, file=sys.stderr)
            return proc.returncode

        # Extract the JSON object from stdout (Invoke-Pester prints host output before JSON).
        json_start = proc.stdout.find("{")
        if json_start == -1:
            print("FAIL: Could not find JSON output from pwsh.", file=sys.stderr)
            print(proc.stdout, file=sys.stderr)
            return 1

        ps_data = json.loads(proc.stdout[json_start:])

    total_count = int(ps_data["total_count"])
    passed_count = int(ps_data["passed_count"])
    failed_count = int(ps_data["failed_count"])
    skipped_count = int(ps_data["skipped_count"])

    actual_by_name = {c["name"]: c["actual"] for c in ps_data["named_cases"]}
    case_results = []
    assertion_failed = False
    for case in named_cases:
        actual = actual_by_name.get(case["name"])
        passed = actual == case["expected"]
        if not passed:
            assertion_failed = True
        case_results.append(
            {
                "describe": case["describe"],
                "name": case["name"],
                "inputs": case["inputs"],
                "expected": case["expected"],
                "actual": actual,
                "passed": passed,
            }
        )

    report = {
        "task": "R09-T060",
        "exercise": "all-your-base",
        "resolved_paths": {
            "solution": solution_rel,
            "test": test_rel,
            "example": example_rel,
        },
        "tool_versions": {
            "python": platform.python_version(),
            "pwsh": ps_data["pwsh_version"],
            "pester": ps_data["pester_version"],
        },
        "pester_counts": {
            "TotalCount": total_count,
            "PassedCount": passed_count,
            "FailedCount": failed_count,
            "SkippedCount": skipped_count,
        },
        "named_cases": case_results,
    }

    results_path = work_dir / "results.json"
    results_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"Pester executed {total_count} cases: "
        f"{passed_count} passed, {failed_count} failed, {skipped_count} skipped."
    )
    for cr in case_results:
        status = "PASS" if cr["passed"] else "FAIL"
        print(
            f"[{status}] {cr['name']}: inputs={cr['inputs']} "
            f"expected={cr['expected']} actual={cr['actual']}"
        )

    if total_count == 0:
        print("FAIL: TotalCount == 0 (zero tests executed).", file=sys.stderr)
        return 1
    if failed_count > 0:
        print(f"FAIL: FailedCount == {failed_count} > 0.", file=sys.stderr)
        return 1
    if assertion_failed:
        print("FAIL: One or more named case assertions failed.", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
