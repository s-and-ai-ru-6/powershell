#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "word-search"
OUT_PATH = Path(__file__).resolve().parent / "results.json"


def run_pester(exercise_src: Path, ref_override_text: str | None = None) -> dict:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    sol_rel = cfg["files"]["solution"][0]
    test_rel = cfg["files"]["test"][0]
    ex_rel = cfg["files"]["example"][0]

    with tempfile.TemporaryDirectory() as tmp:
        work_dir = Path(tmp) / "exercise"
        shutil.copytree(exercise_src, work_dir)
        ex_text = ref_override_text if ref_override_text is not None else (work_dir / ex_rel).read_text(encoding="utf-8")
        (work_dir / sol_rel).write_text(ex_text, encoding="utf-8")

        ps_cmd = f"""
$ErrorActionPreference = 'Stop'
Import-Module Pester
$res = Invoke-Pester -Path './{test_rel}' -PassThru -Output None
$failedNames = @($res.Failed | ForEach-Object {{ $_.ExpandedName }})
$passedNames = @($res.Passed | ForEach-Object {{ $_.ExpandedName }})
[PSCustomObject]@{{
    TotalCount = $res.TotalCount
    PassedCount = $res.PassedCount
    FailedCount = $res.FailedCount
    SkippedCount = $res.SkippedCount
    PassedTests = $passedNames
    FailedTests = $failedNames
    PwshVersion = $PSVersionTable.PSVersion.ToString()
    PesterVersion = (Get-Module Pester).Version.ToString()
}} | ConvertTo-Json -Compress
"""
        proc = subprocess.run(
            ["pwsh", "-NoProfile", "-Command", ps_cmd],
            cwd=work_dir,
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"pwsh failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        if data["TotalCount"] == 0:
            raise RuntimeError("Pester executed 0 tests (TotalCount == 0)")
        return data


def main() -> int:
    baseline_proc = subprocess.run(
        ["git", "show", "main:exercises/practice/word-search/.meta/WordSearch.example.ps1"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
    )
    if baseline_proc.returncode != 0:
        print(f"FAIL: could not read baseline from main: {baseline_proc.stderr}", file=sys.stderr)
        return 1

    before = run_pester(EXERCISE_DIR, ref_override_text=baseline_proc.stdout)
    after = run_pester(EXERCISE_DIR)

    for label, run in (("before", before), ("after", after)):
        if run["FailedCount"] > 0:
            print(f"FAIL: {label} failed {run['FailedCount']} tests: {run['FailedTests']}", file=sys.stderr)
            return 1

    if before["PassedTests"] != after["PassedTests"]:
        print("FAIL: before/after passed test lists differ", file=sys.stderr)
        return 1

    report = {
        "task": "R09-T024",
        "exercise": "exercises/practice/word-search",
        "tool_versions": {
            "python": sys.version.split()[0],
            "pwsh": after["PwshVersion"],
            "pester": after["PesterVersion"],
        },
        "before_run": before,
        "after_run": after,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: before and after both passed all {after['TotalCount']} tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
