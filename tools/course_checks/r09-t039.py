#!/usr/bin/env python3
"""Run list-ops reference tests in an isolated copy of the exercise."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

EXERCISE_REL = Path("exercises/practice/list-ops")


def load_paths(exercise_dir: Path) -> dict[str, Path]:
    config = json.loads((exercise_dir / ".meta/config.json").read_text(encoding="utf-8"))
    files = config["files"]
    return {
        "solution": exercise_dir / files["solution"][0],
        "test": exercise_dir / files["test"][0],
        "example": exercise_dir / files["example"][0],
    }


def run_pester(exercise_dir: Path) -> dict[str, Any]:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        return {
            "executed": False,
            "returncode": 127,
            "error": "PowerShell 7 (pwsh) is required.",
            "total_count": 0,
            "passed_count": 0,
            "failed_count": 0,
            "tests": [],
        }

    with tempfile.TemporaryDirectory(prefix="r09_t039_") as temp_name:
        work_exercise = Path(temp_name) / "list-ops"
        shutil.copytree(exercise_dir, work_exercise)
        work_paths = load_paths(work_exercise)
        shutil.copyfile(work_paths["example"], work_paths["solution"])

        test_path = str(work_paths["test"]).replace("'", "''")
        command = (
            "$ErrorActionPreference = 'Stop'; "
            "$pester = Get-Module -ListAvailable -Name Pester | "
            "Sort-Object Version -Descending | Select-Object -First 1; "
            "if (-not $pester) { Write-Error 'Pester is not installed.'; exit 2 }; "
            f"$result = Invoke-Pester -Path '{test_path}' -PassThru; "
            "$tests = @($result.Tests | ForEach-Object { "
            "[ordered]@{ name = $_.Name; expandedPath = $_.ExpandedPath; result = $_.Result } "
            "}); "
            "$summary = [ordered]@{ "
            "pwshVersion = $PSVersionTable.PSVersion.ToString(); "
            "pesterVersion = $pester.Version.ToString(); "
            "totalCount = [int]$result.TotalCount; "
            "passedCount = [int]$result.PassedCount; "
            "failedCount = [int]$result.FailedCount; "
            "skippedCount = [int]$result.SkippedCount; "
            "tests = $tests "
            "}; "
            "Write-Output ('__PESTER_JSON__' + ($summary | ConvertTo-Json -Depth 5 -Compress)); "
            "if ($result.TotalCount -eq 0 -or $result.FailedCount -gt 0) { exit 1 }"
        )
        process = subprocess.run(
            [pwsh, "-NoProfile", "-Command", command],
            cwd=work_exercise,
            capture_output=True,
            text=True,
        )

    parsed: dict[str, Any] = {}
    for line in process.stdout.splitlines():
        if line.startswith("__PESTER_JSON__"):
            parsed = json.loads(line[len("__PESTER_JSON__") :])
            break

    return {
        "executed": True,
        "returncode": process.returncode,
        "pwsh_version": parsed.get("pwshVersion"),
        "pester_version": parsed.get("pesterVersion"),
        "total_count": parsed.get("totalCount", 0),
        "passed_count": parsed.get("passedCount", 0),
        "failed_count": parsed.get("failedCount", 0),
        "skipped_count": parsed.get("skippedCount", 0),
        "tests": parsed.get("tests", []),
        "stdout": process.stdout,
        "stderr": process.stderr,
    }


def main(argv: list[str] | None = None) -> int:
    repository_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Run list-ops tests against its reference implementation.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=repository_root / EXERCISE_REL,
        help="Exercise directory to test (defaults to exercises/practice/list-ops).",
    )
    args = parser.parse_args(argv)

    report = run_pester(args.exercise_dir.resolve())
    print(json.dumps(report, indent=2))
    return 0 if (
        report["executed"]
        and report["returncode"] == 0
        and report["total_count"] > 0
        and report["failed_count"] == 0
    ) else 1


if __name__ == "__main__":
    sys.exit(main())
