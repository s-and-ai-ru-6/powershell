#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "swift-scheduling"
OUT_PATH = Path(__file__).resolve().parent / "results.json"


def run_pwsh(script: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pwsh", "-NoProfile", "-Command", script],
        cwd=cwd,
        text=True,
        capture_output=True,
    )


def run_pester(exercise_src: Path, mutate_now: bool = False) -> dict:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    sol_rel = cfg["files"]["solution"][0]
    test_rel = cfg["files"]["test"][0]
    ex_rel = cfg["files"]["example"][0]

    with tempfile.TemporaryDirectory() as tmp:
        work_dir = Path(tmp) / "exercise"
        shutil.copytree(exercise_src, work_dir)
        ex_text = (work_dir / ex_rel).read_text(encoding="utf-8")
        if mutate_now:
            mutated = ex_text.replace("$Date.AddHours(2)", "$Date.AddHours(1)", 1)
            if mutated == ex_text:
                raise RuntimeError("Failed to apply Now($Date) mutation")
            ex_text = mutated
        (work_dir / sol_rel).write_text(ex_text, encoding="utf-8")

        ps_cmd = f"""
$ErrorActionPreference = 'Stop'
Import-Module Pester
$res = Invoke-Pester -Path './{test_rel}' -PassThru -Output None
$failedNames = @($res.Failed | ForEach-Object {{ $_.ExpandedName }})
[PSCustomObject]@{{
    TotalCount = $res.TotalCount
    PassedCount = $res.PassedCount
    FailedCount = $res.FailedCount
    SkippedCount = $res.SkippedCount
    FailedTests = $failedNames
    PwshVersion = $PSVersionTable.PSVersion.ToString()
    PesterVersion = (Get-Module Pester).Version.ToString()
}} | ConvertTo-Json -Compress
"""
        proc = run_pwsh(ps_cmd, work_dir)
        if proc.returncode != 0:
            raise RuntimeError(f"pwsh failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        if data["TotalCount"] == 0:
            raise RuntimeError("Pester executed 0 tests (TotalCount == 0)")
        return data


def run_minimal_comparison(exercise_src: Path) -> dict:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    ex_rel = cfg["files"]["example"][0]
    ex_text = (exercise_src / ex_rel).read_text(encoding="utf-8")
    mut_text = ex_text.replace("$Date.AddHours(2)", "$Date.AddHours(1)", 1)

    with tempfile.TemporaryDirectory() as tmp:
        orig_ps1 = Path(tmp) / "orig.ps1"
        mut_ps1 = Path(tmp) / "mut.ps1"
        orig_ps1.write_text(ex_text, encoding="utf-8")
        mut_ps1.write_text(mut_text, encoding="utf-8")

        ps_cmd = f"""
$ErrorActionPreference = 'Stop'
$inputDt = [Datetime]::New(2000, 1, 1, 0, 0, 0)
. '{orig_ps1}'
$origOut = (Invoke-SwiftScheduling -MeetingStart $inputDt -Description 'NOW').ToString('s')
. '{mut_ps1}'
$mutOut = (Invoke-SwiftScheduling -MeetingStart $inputDt -Description 'NOW').ToString('s')
[PSCustomObject]@{{
    InputMeetingStart = $inputDt.ToString('s')
    InputDescription = 'NOW'
    Expected = '2000-01-01T02:00:00'
    OriginalActual = $origOut
    MutantActual = $mutOut
}} | ConvertTo-Json -Compress
"""
        proc = run_pwsh(ps_cmd, Path(tmp))
        if proc.returncode != 0:
            raise RuntimeError(f"minimal check failed: {proc.stderr or proc.stdout}")
        return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> int:
    orig = run_pester(EXERCISE_DIR, mutate_now=False)
    if orig["FailedCount"] > 0:
        print(f"FAIL: reference failed {orig['FailedCount']} tests: {orig['FailedTests']}", file=sys.stderr)
        return 1

    mutant = run_pester(EXERCISE_DIR, mutate_now=True)
    expected_failing = "NOW translates to two hours later"
    if mutant["FailedCount"] == 0 or not any(expected_failing in t for t in mutant["FailedTests"]):
        print(f"FAIL: mutant was not rejected by '{expected_failing}': {mutant}", file=sys.stderr)
        return 1

    minimal = run_minimal_comparison(EXERCISE_DIR)
    if minimal["OriginalActual"] != minimal["Expected"]:
        print(f"FAIL: original mismatch: {minimal}", file=sys.stderr)
        return 1
    if minimal["MutantActual"] == minimal["Expected"]:
        print(f"FAIL: mutant unexpectedly matched expected: {minimal}", file=sys.stderr)
        return 1

    report = {
        "task": "R09-T023",
        "exercise": "exercises/practice/swift-scheduling",
        "tool_versions": {
            "python": sys.version.split()[0],
            "pwsh": orig["PwshVersion"],
            "pester": orig["PesterVersion"],
        },
        "reference_run": orig,
        "mutant_run": mutant,
        "minimal_case": minimal,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {orig['TotalCount']} reference tests passed; mutant rejected by {mutant['FailedTests']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
