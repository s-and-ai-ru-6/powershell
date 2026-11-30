#!/usr/bin/env python3
"""Verification harness for R09-T057 (resistor-color-duo reference & micro-examples)."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "resistor-color-duo"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"
REPORT_PATH = Path(__file__).resolve().parent / "report.md"

NAMED_CASES = [
    "Test Get-ColorCodeValue.Brown and blac",
    "Test Get-ColorCodeValue.Blue and grey",
]

EXPECTED_CASES = [
    {"name": "Test Get-ColorCodeValue.Brown and blac", "input": ["brown", "black"], "expected": 10},
    {"name": "Test Get-ColorCodeValue.Blue and grey", "input": ["blue", "grey"], "expected": 68},
    {"name": "Test Get-ColorCodeValue.Yellow and violet", "input": ["yellow", "violet"], "expected": 47},
    {"name": "Test Get-ColorCodeValue.White and red", "input": ["white", "red"], "expected": 92},
    {"name": "Test Get-ColorCodeValue.Orange and orange", "input": ["orange", "orange"], "expected": 33},
    {"name": "Test Get-ColorCodeValue.Ignore extra colors", "input": ["green", "brown", "orange"], "expected": 51},
    {"name": "Test Get-ColorCodeValue.Black and brown, one-digit", "input": ["black", "brown"], "expected": 1},
]


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def verify_learner_stub_unsolved(solution_rel: str) -> None:
    stub_path = EXERCISE_DIR / solution_rel
    content = stub_path.read_text(encoding="utf-8")
    if 'throw "please implement this function"' not in content.lower():
        raise AssertionError(
            f"Learner stub {stub_path} appears modified; expected 'throw \"Please implement this function\"'"
        )


def verify_hints_present() -> None:
    if not HINTS_PATH.exists():
        raise AssertionError(f"Published hint file missing: {HINTS_PATH}")
    hints_text = HINTS_PATH.read_text(encoding="utf-8")
    for required in (
        "return $firstColor * 10 + $secondColor",
        "Get-TwoDigitPair",
        "Get-TwoDigitPairWithLeak",
        "15",
        "@(10, 15)",
    ):
        if required not in hints_text:
            raise AssertionError(f"Expected '{required}' in {HINTS_PATH}")


def find_pwsh() -> str:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError(
            "pwsh (PowerShell) executable not found in PATH; cannot run Invoke-Pester -PassThru."
        )
    return pwsh


def run_pester_in_temp(pwsh: str, example_path: Path, solution_rel: str, test_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="resistor_color_duo_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "resistor-color-duo"
        # Copy the full exercise directory including dotfiles (.meta, .docs, etc.)
        shutil.copytree(EXERCISE_DIR, tmp_exercise)

        dest_solution = tmp_exercise / solution_rel
        shutil.copy2(example_path, dest_solution)

        test_file = tmp_exercise / test_rel
        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$pester = Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1; "
            "if (-not $pester) { throw 'Pester module is not installed' }; "
            "Import-Module Pester -Force; "
            f"$res = Invoke-Pester -Path '{test_file}' -PassThru; "
            "$tests = @($res.Tests | ForEach-Object { "
            "[ordered]@{ name = $_.ExpandedPath; result = $_.Result; passed = ($_.Result -eq 'Passed') } "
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
                f"pwsh exited with code {proc.returncode}.\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

        stdout = proc.stdout.strip()
        json_start = stdout.rfind("\n{")
        json_text = stdout[json_start + 1 :] if json_start != -1 else stdout[stdout.find("{") :]
        data = json.loads(json_text)

        total = int(data.get("totalCount", 0))
        failed = int(data.get("failedCount", -1))
        if total == 0:
            raise AssertionError("Zero tests executed (TotalCount == 0).")
        if failed > 0:
            raise AssertionError(f"{failed} test(s) failed out of {total}.")

        return data


def run_micro_examples(pwsh: str) -> dict:
    ps_script = """
$ErrorActionPreference = 'Stop'

function Get-TwoDigitPair {
    param([int]$Tens, [int]$Ones)
    $scaled = $Tens * 10
    return $scaled + $Ones
}

function Get-TwoDigitPairWithLeak {
    param([int]$Tens, [int]$Ones)
    $Tens * 10
    return $Tens * 10 + $Ones
}

$clean = Get-TwoDigitPair -Tens 1 -Ones 5
$leak = Get-TwoDigitPairWithLeak -Tens 1 -Ones 5

$out = [ordered]@{
    clean = [ordered]@{
        value = $clean
        type = $clean.GetType().FullName
        isArray = ($clean -is [System.Array])
    }
    leak = [ordered]@{
        value = $leak
        type = $leak.GetType().FullName
        isArray = ($leak -is [System.Array])
        count = $leak.Count
    }
}
$out | ConvertTo-Json -Depth 5
""".strip()

    proc = subprocess.run(
        [pwsh, "-NoProfile", "-NonInteractive", "-Command", ps_script],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Micro-example pwsh exited with code {proc.returncode}.\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )

    data = json.loads(proc.stdout.strip())

    if data["clean"]["value"] != 15 or data["clean"]["isArray"] is not False:
        raise AssertionError(f"Clean micro-example unexpected output: {data['clean']}")
    if data["leak"]["value"] != [10, 15] or data["leak"]["isArray"] is not True or data["leak"]["count"] != 2:
        raise AssertionError(f"Pitfall micro-example unexpected output: {data['leak']}")

    return data


def main() -> int:
    config = load_config()
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]
    example_path = EXERCISE_DIR / example_rel

    verify_learner_stub_unsolved(solution_rel)
    verify_hints_present()

    pwsh = find_pwsh()
    ref_result = run_pester_in_temp(pwsh, example_path, solution_rel, test_rel)
    micro_result = run_micro_examples(pwsh)

    ref_by_name = {t["name"]: t["passed"] for t in ref_result["tests"]}
    for case in NAMED_CASES:
        if not ref_by_name.get(case, False):
            raise AssertionError(f"Named case failed on reference: {case}")

    for c in EXPECTED_CASES:
        if not ref_by_name.get(c["name"], False):
            raise AssertionError(f"Enabled case failed on reference: {c['name']}")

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
            "skippedCount": ref_result["skippedCount"],
        },
        "cases": [
            {
                "name": c["name"],
                "input": c["input"],
                "expected": c["expected"],
                "passed": ref_by_name.get(c["name"]),
            }
            for c in EXPECTED_CASES
        ],
        "microExamples": {
            "cleanExplicitReturn": {
                "input": {"Tens": 1, "Ones": 5},
                "expected": {"value": 15, "isArray": False},
                "actual": micro_result["clean"],
            },
            "leakedOutputBeforeReturn": {
                "input": {"Tens": 1, "Ones": 5},
                "expected": {"value": [10, 15], "isArray": True, "count": 2},
                "actual": micro_result["leak"],
            },
        },
    }

    RESULTS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# R09-T057 Verification Report",
        "",
        "## Tool Versions",
        f"- Python: `{payload['toolVersions']['python']}`",
        f"- PowerShell (`pwsh`): `{payload['toolVersions']['pwsh']}`",
        f"- Pester: `{payload['toolVersions']['pester']}`",
        "",
        "## Summary",
        f"- Reference (`{example_rel}`): {ref_result['passedCount']}/{ref_result['totalCount']} passed, {ref_result['failedCount']} failed",
        f"- Learner stub (`{solution_rel}`): verified unsolved (`throw \"Please implement this function\"`)",
        f"- Published hint: `{HINTS_PATH.relative_to(REPO_ROOT)}`",
        "",
        "## Pester Cases",
        "| Test Case | Input | Expected | Passed |",
        "|---|---|---|---|",
    ]
    for c in payload["cases"]:
        lines.append(f"| `{c['name']}` | `{c['input']}` | `{c['expected']}` | `{c['passed']}` |")

    lines.extend(
        [
            "",
            "## Micro-Examples (Explicit `return` vs Leaked Output)",
            "| Snippet | Input | Expected | Actual | Type |",
            "|---|---|---|---|---|",
            f"| `Get-TwoDigitPair` | `Tens=1, Ones=5` | `15` (scalar) | `{micro_result['clean']['value']}` | `{micro_result['clean']['type']}` |",
            f"| `Get-TwoDigitPairWithLeak` | `Tens=1, Ones=5` | `[10, 15]` (array) | `{micro_result['leak']['value']}` | `{micro_result['leak']['type']}` |",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        f"PASS: reference={ref_result['passedCount']}/{ref_result['totalCount']}, "
        f"clean={micro_result['clean']['value']}, leak={micro_result['leak']['value']}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
