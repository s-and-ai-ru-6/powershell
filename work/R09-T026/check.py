#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "bowling"
ALT_PATH = Path(__file__).resolve().parent / "Bowling.alt.ps1"
OUT_PATH = Path(__file__).resolve().parent / "results.json"


def run_pester(exercise_src: Path, impl_path: Path) -> dict:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    sol_rel = cfg["files"]["solution"][0]
    test_rel = cfg["files"]["test"][0]

    with tempfile.TemporaryDirectory() as tmp:
        work_dir = Path(tmp) / "exercise"
        shutil.copytree(exercise_src, work_dir)
        (work_dir / sol_rel).write_text(impl_path.read_text(encoding="utf-8"), encoding="utf-8")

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
    cfg = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    ref_path = EXERCISE_DIR / cfg["files"]["example"][0]

    ref_run = run_pester(EXERCISE_DIR, ref_path)
    alt_run = run_pester(EXERCISE_DIR, ALT_PATH)

    for label, run in (("reference", ref_run), ("alternative", alt_run)):
        if run["FailedCount"] > 0:
            print(f"FAIL: {label} failed {run['FailedCount']} tests: {run['FailedTests']}", file=sys.stderr)
            return 1

    if ref_run["PassedTests"] != alt_run["PassedTests"]:
        print("FAIL: reference and alternative passed test lists differ", file=sys.stderr)
        return 1

    report = {
        "task": "R09-T026",
        "exercise": "exercises/practice/bowling",
        "tool_versions": {
            "python": sys.version.split()[0],
            "pwsh": ref_run["PwshVersion"],
            "pester": ref_run["PesterVersion"],
        },
        "reference_run": ref_run,
        "alternative_run": alt_run,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: reference and alternative both passed all {ref_run['TotalCount']} tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
