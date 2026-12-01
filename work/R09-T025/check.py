#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "wordy"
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


def run_scaling_benchmark(exercise_src: Path) -> list[dict]:
    cfg = json.loads((exercise_src / ".meta" / "config.json").read_text(encoding="utf-8"))
    ex_path = exercise_src / cfg["files"]["example"][0]

    cases = [
        {"tokens": 1, "question": "What is 5?", "expected": 5},
        {"tokens": 11, "question": "What is 1" + " plus 1" * 5 + "?", "expected": 6},
        {"tokens": 51, "question": "What is 1" + " plus 1" * 25 + "?", "expected": 26},
    ]

    ps_cases = json.dumps(cases)
    ps_cmd = f"""
$ErrorActionPreference = 'Stop'
. '{ex_path}'
$null = Get-Answer -Question 'What is 0?'
$cases = '{ps_cases}' | ConvertFrom-Json
$results = foreach ($c in $cases) {{
    $actual = Get-Answer -Question $c.question
    if ($actual -ne $c.expected) {{
        throw "Correctness check failed for tokens=$($c.tokens): expected $($c.expected), got $actual"
    }}
    $samples = for ($i = 0; $i -lt 7; $i++) {{
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $null = Get-Answer -Question $c.question
        $sw.Stop()
        [Math]::Round($sw.Elapsed.TotalMilliseconds, 4)
    }}
    [PSCustomObject]@{{
        tokens = $c.tokens
        expected = $c.expected
        actual = $actual
        samples_ms = $samples
    }}
}}
$results | ConvertTo-Json -Compress
"""
    proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"benchmark failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    rows = json.loads(proc.stdout.strip().splitlines()[-1])
    for row in rows:
        row["median_ms"] = round(statistics.median(row["samples_ms"]), 4)
    return rows


def main() -> int:
    pester = run_pester(EXERCISE_DIR)
    if pester["FailedCount"] > 0:
        print(f"FAIL: reference failed {pester['FailedCount']} tests: {pester['FailedTests']}", file=sys.stderr)
        return 1

    scaling = run_scaling_benchmark(EXERCISE_DIR)
    report = {
        "task": "R09-T025",
        "exercise": "exercises/practice/wordy",
        "tool_versions": {
            "python": sys.version.split()[0],
            "pwsh": pester["PwshVersion"],
            "pester": pester["PesterVersion"],
        },
        "reference_run": pester,
        "scaling": scaling,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = ", ".join(f"{r['tokens']} tokens -> {r['median_ms']} ms" for r in scaling)
    print(f"PASS: {pester['TotalCount']} reference tests passed; medians: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
