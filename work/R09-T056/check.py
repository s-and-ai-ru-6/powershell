#!/usr/bin/env python3
"""Verification harness for R09-T056 (pangram reference vs alternative)."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "pangram"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
ALTERNATIVE_PATH = Path(__file__).resolve().parent / "alternative_pangram.ps1"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
REPORT_PATH = Path(__file__).resolve().parent / "report.md"

NAMED_CASES = [
    "PangramTests.empty sentence",
    "PangramTests.perfect lower case",
]

EXPECTED_CASES = [
    {"name": "PangramTests.empty sentence", "input": "", "expected": False},
    {"name": "PangramTests.perfect lower case", "input": "abcdefghijklmnopqrstuvwxyz", "expected": True},
    {"name": "PangramTests.only lower case", "input": "the quick brown fox jumps over the lazy dog", "expected": True},
    {"name": "PangramTests.missing the letter 'x'", "input": "a quick movement of the enemy will jeopardize five gunboats", "expected": False},
    {"name": "PangramTests.missing the letter 'h'", "input": "five boxing wizards jump quickly at it", "expected": False},
    {"name": "PangramTests.with underscores", "input": "the_quick_brown_fox_jumps_over_the_lazy_dog", "expected": True},
    {"name": "PangramTests.with numbers", "input": "the 1 quick brown fox jumps over the 2 lazy dogs", "expected": True},
    {"name": "PangramTests.missing letters replaced by numbers", "input": "7h3 qu1ck brown fox jumps ov3r 7h3 lazy dog", "expected": False},
    {"name": "PangramTests.mixed case and punctuation", "input": '"Five quacking Zephyrs jolt my wax bed."', "expected": True},
    {"name": "PangramTests.a-m and A-M are 26 different characters but not a pangram", "input": "abcdefghijklm ABCDEFGHIJKLM", "expected": False},
]


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def verify_learner_stub_unsolved(solution_rel: str) -> None:
    stub_path = EXERCISE_DIR / solution_rel
    content = stub_path.read_text(encoding="utf-8")
    if 'Throw "Please implement this function"' not in content:
        raise AssertionError(
            f"Learner stub {stub_path} appears modified; expected Throw \"Please implement this function\""
        )


def run_pester_in_temp(label: str, impl_source: Path, solution_rel: str, test_rel: str) -> dict:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError(
            "pwsh (PowerShell) executable not found in PATH; cannot run Invoke-Pester -PassThru."
        )

    with tempfile.TemporaryDirectory(prefix=f"pangram_{label}_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "pangram"
        # Copy the full exercise directory including dotfiles (.meta, .docs, etc.)
        shutil.copytree(EXERCISE_DIR, tmp_exercise)

        dest_solution = tmp_exercise / solution_rel
        shutil.copy2(impl_source, dest_solution)

        test_file = tmp_exercise / test_rel
        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$pester = Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1; "
            "if (-not $pester) { throw 'Pester module is not installed' }; "
            "Import-Module Pester -Force; "
            f"$res = Invoke-Pester -Path '{test_file}' -PassThru; "
            "$tests = @($res.Tests | ForEach-Object { "
            "[ordered]@{ name = $_.ExpandedName; result = $_.Result; passed = ($_.Result -eq 'Passed') } "
            "}); "
            "$out = [ordered]@{ "
            "pwshVersion = $PSVersionTable.PSVersion.ToString(); "
            "pesterVersion = $pester.Version.ToString(); "
            "totalCount = $res.TotalCount; "
            "passedCount = $res.PassedCount; "
            "failedCount = $res.FailedCount; "
            "skippedCount = $res.SkippedCount; "
            "tests = $tests "
            "}; "
            "$out | ConvertTo-Json -Depth 5"
        )

        proc = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-Command", ps_script],
            cwd=str(tmp_exercise),
            capture_output=True,
            text=True,
        )

        if proc.returncode != 0:
            raise RuntimeError(
                f"[{label}] pwsh exited with code {proc.returncode}.\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

        # Extract JSON object from stdout (Pester prints test output before ConvertTo-Json)
        stdout = proc.stdout.strip()
        json_start = stdout.rfind("\n{")
        json_text = stdout[json_start + 1 :] if json_start != -1 else stdout[stdout.find("{") :]
        data = json.loads(json_text)

        total = int(data.get("totalCount", 0))
        failed = int(data.get("failedCount", -1))
        if total == 0:
            raise AssertionError(f"[{label}] Zero tests executed (TotalCount == 0).")
        if failed > 0:
            raise AssertionError(f"[{label}] {failed} test(s) failed out of {total}.")

        return data


def main() -> int:
    config = load_config()
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]
    example_path = EXERCISE_DIR / example_rel

    verify_learner_stub_unsolved(solution_rel)

    ref_result = run_pester_in_temp("reference", example_path, solution_rel, test_rel)
    alt_result = run_pester_in_temp("alternative", ALTERNATIVE_PATH, solution_rel, test_rel)

    ref_by_name = {t["name"]: t["passed"] for t in ref_result["tests"]}
    alt_by_name = {t["name"]: t["passed"] for t in alt_result["tests"]}

    for case in NAMED_CASES:
        if not ref_by_name.get(case, False):
            raise AssertionError(f"Named case failed on reference: {case}")
        if not alt_by_name.get(case, False):
            raise AssertionError(f"Named case failed on alternative: {case}")

    if ref_by_name != alt_by_name:
        raise AssertionError("Reference and alternative test outcomes diverged.")

    payload = {
        "toolVersions": {
            "python": platform.python_version(),
            "pwsh": ref_result["pwshVersion"],
            "pester": ref_result["pesterVersion"],
        },
        "config": {
            "solution": solution_rel,
            "test": test_rel,
            "example": example_rel,
        },
        "reference": {
            "totalCount": ref_result["totalCount"],
            "passedCount": ref_result["passedCount"],
            "failedCount": ref_result["failedCount"],
        },
        "alternative": {
            "totalCount": alt_result["totalCount"],
            "passedCount": alt_result["passedCount"],
            "failedCount": alt_result["failedCount"],
        },
        "cases": [
            {
                "name": c["name"],
                "input": c["input"],
                "expected": c["expected"],
                "referencePassed": ref_by_name.get(c["name"]),
                "alternativePassed": alt_by_name.get(c["name"]),
            }
            for c in EXPECTED_CASES
        ],
    }

    RESULTS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# R09-T056 Verification Report",
        "",
        "## Tool Versions",
        f"- Python: `{payload['toolVersions']['python']}`",
        f"- PowerShell (`pwsh`): `{payload['toolVersions']['pwsh']}`",
        f"- Pester: `{payload['toolVersions']['pester']}`",
        "",
        "## Summary",
        f"- Reference (`{example_rel}`): {ref_result['passedCount']}/{ref_result['totalCount']} passed, {ref_result['failedCount']} failed",
        f"- Alternative (`work/R09-T056/alternative_pangram.ps1`): {alt_result['passedCount']}/{alt_result['totalCount']} passed, {alt_result['failedCount']} failed",
        "- Learner stub (`Pangram.ps1`): verified unsolved (`Throw \"Please implement this function\"`)",
        "",
        "## Cases",
        "| Test Case | Input | Expected | Reference | Alternative |",
        "|---|---|---|---|---|",
    ]
    for c in payload["cases"]:
        lines.append(
            f"| `{c['name']}` | `{c['input']}` | `{c['expected']}` | `{c['referencePassed']}` | `{c['alternativePassed']}` |"
        )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        f"PASS: reference={ref_result['passedCount']}/{ref_result['totalCount']}, "
        f"alternative={alt_result['passedCount']}/{alt_result['totalCount']}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
