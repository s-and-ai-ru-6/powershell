#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "saddle-points"
OUT_PATH = Path(__file__).resolve().parent / "results.json"


def run_pester(exercise_src: Path) -> dict:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    sol_rel = cfg["files"]["solution"][0]
    test_rel = cfg["files"]["test"][0]
    ex_rel = cfg["files"]["example"][0]

    with tempfile.TemporaryDirectory() as tmp:
        work_dir = Path(tmp) / "exercise"
        shutil.copytree(exercise_src, work_dir)
        (work_dir / sol_rel).write_text((work_dir / ex_rel).read_text(encoding="utf-8"), encoding="utf-8")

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


def run_micro_examples() -> dict:
    ps_cmd = """
$ErrorActionPreference = 'Stop'
function Get-SingleItem {
    $items = @('only-one')
    $items
}
$unrolled = Get-SingleItem
$unrolledIsArray = ($unrolled -is [array])
$unrolledType = $unrolled.GetType().Name

function Get-PreservedArray {
    $items = @('only-one')
    ,$items
}
$preserved = Get-PreservedArray
$preservedIsArray = ($preserved -is [array])
$preservedCount = $preserved.Count

[PSCustomObject]@{
    UnrolledIsArray = $unrolledIsArray
    UnrolledType = $unrolledType
    PreservedIsArray = $preservedIsArray
    PreservedCount = $preservedCount
} | ConvertTo-Json -Compress
"""
    proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"micro-examples failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> int:
    pester = run_pester(EXERCISE_DIR)
    if pester["FailedCount"] > 0:
        print(f"FAIL: reference failed {pester['FailedCount']} tests: {pester['FailedTests']}", file=sys.stderr)
        return 1

    micro = run_micro_examples()
    if micro["UnrolledIsArray"] is not False or micro["UnrolledType"] != "String":
        print(f"FAIL: unexpected unrolled micro-example output: {micro}", file=sys.stderr)
        return 1
    if micro["PreservedIsArray"] is not True or micro["PreservedCount"] != 1:
        print(f"FAIL: unexpected preserved micro-example output: {micro}", file=sys.stderr)
        return 1

    report = {
        "task": "R09-T027",
        "exercise": "exercises/practice/saddle-points",
        "tool_versions": {
            "python": sys.version.split()[0],
            "pwsh": pester["PwshVersion"],
            "pester": pester["PesterVersion"],
        },
        "reference_run": pester,
        "micro_examples": micro,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {pester['TotalCount']} reference tests passed; both micro-examples verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
