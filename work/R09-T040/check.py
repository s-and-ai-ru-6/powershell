#!/usr/bin/env python3
"""Verify the intergalactic-transmission contract examples in isolation."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPOSITORY_ROOT / "exercises/practice/intergalactic-transmission"
EVIDENCE_PATH = Path(__file__).resolve().parent / "results.json"
ANCHORS = (
    "IntergalacticTransmission test cases",
    "empty message",
    "0x00 is transmitted as 0x0000",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_paths(exercise_dir: Path) -> dict[str, Path]:
    config = json.loads((exercise_dir / ".meta/config.json").read_text(encoding="utf-8"))
    files = config["files"]
    return {
        "solution": exercise_dir / files["solution"][0],
        "test": exercise_dir / files["test"][0],
        "example": exercise_dir / files["example"][0],
    }


def learner_hashes() -> dict[str, str]:
    paths = load_paths(EXERCISE_DIR)
    return {
        "solution": sha256_file(paths["solution"]),
        "test": sha256_file(paths["test"]),
    }


def run_checked_case(
    exercise_dir: Path,
    solution_override: str | None = None,
    test_override: str | None = None,
) -> dict[str, Any]:
    before = learner_hashes()
    report = run_pester(exercise_dir, solution_override, test_override)
    after = learner_hashes()
    report["working_tree_hashes_unchanged"] = before == after
    return report


def run_pester(
    exercise_dir: Path,
    solution_override: str | None = None,
    test_override: str | None = None,
) -> dict[str, Any]:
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

    with tempfile.TemporaryDirectory(prefix="r09_t040_pester_") as temp_name:
        work_exercise = Path(temp_name) / "intergalactic-transmission"
        shutil.copytree(exercise_dir, work_exercise)
        paths = load_paths(work_exercise)
        if solution_override is not None:
            paths["solution"].write_text(solution_override, encoding="utf-8")
        else:
            shutil.copyfile(paths["example"], paths["solution"])
        if test_override is not None:
            paths["test"].write_text(test_override, encoding="utf-8")

        test_path = str(paths["test"]).replace("'", "''")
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


def trace_contract_cases(example: Path) -> dict[str, Any]:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError("PowerShell 7 (pwsh) is required to verify contract examples.")

    with tempfile.TemporaryDirectory(prefix="r09_t040_trace_") as temp_name:
        copy = Path(temp_name) / "IntergalacticTransmission.example.ps1"
        shutil.copyfile(example, copy)
        example_path = str(copy).replace("'", "''")
        command = (
            f". '{example_path}'; "
            "$empty = @(Invoke-Transmitter -Sequence @()); "
            "$zero = @(Invoke-Transmitter -Sequence @(0x00)); "
            "$result = [ordered]@{ "
            "emptyMessage = [ordered]@{ input = @(); expected = @(); actual = $empty }; "
            "zeroByte = [ordered]@{ input = @(0); expected = @(0, 0); actual = $zero } "
            "}; "
            "Write-Output ('__TRACE_JSON__' + ($result | ConvertTo-Json -Depth 4 -Compress))"
        )
        process = subprocess.run([pwsh, "-NoProfile", "-Command", command], capture_output=True, text=True)
    if process.returncode != 0:
        raise RuntimeError(f"Contract trace failed: {process.stderr}")

    for line in process.stdout.splitlines():
        if line.startswith("__TRACE_JSON__"):
            return json.loads(line[len("__TRACE_JSON__") :])
    raise RuntimeError(f"Contract trace did not emit JSON: {process.stdout}")


def get_tool_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {"python3": platform.python_version(), "pwsh": None, "pester": None}
    pwsh = shutil.which("pwsh")
    if pwsh:
        process = subprocess.run([pwsh, "--version"], capture_output=True, text=True)
        versions["pwsh"] = process.stdout.strip() or process.stderr.strip()
        pester_process = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-Command",
                "(Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1).Version.ToString()",
            ],
            capture_output=True,
            text=True,
        )
        if pester_process.returncode == 0:
            versions["pester"] = pester_process.stdout.strip() or None
    return versions


def main() -> int:
    paths = load_paths(EXERCISE_DIR)
    before = learner_hashes()
    stub_unsolved = 'Throw "Please implement this function"' in paths["solution"].read_text(encoding="utf-8")
    test_text = paths["test"].read_text(encoding="utf-8")
    expected_test_count = len(re.findall(r'(?m)^\s*It\s+"', test_text))
    executed_paths = re.findall(r'(?m)^\s*(?:Describe|It)\s+"([^"]+)"', test_text)
    reference_run = run_checked_case(EXERCISE_DIR)
    contract_trace = trace_contract_cases(paths["example"])
    after_trace = learner_hashes()

    wrong_reference = (
        "Function Invoke-Transmitter { param([byte[]]$Sequence) @(255) }\n"
        "Function Invoke-Receiver { param([byte[]]$Sequence) @(255) }\n"
    )
    zero_tests = 'BeforeAll { . "./IntergalacticTransmission.ps1" }\nDescribe "Empty" { }\n'
    invalid_reference = "Function Invoke-Transmitter { syntax error\n"
    assertion_failure = run_checked_case(EXERCISE_DIR, solution_override=wrong_reference)
    zero_test_run = run_checked_case(EXERCISE_DIR, test_override=zero_tests)
    nonzero_child = run_checked_case(EXERCISE_DIR, solution_override=invalid_reference)
    learner_stub = run_checked_case(
        EXERCISE_DIR,
        solution_override=paths["solution"].read_text(encoding="utf-8"),
    )
    after_all = learner_hashes()

    expected_contract = {
        "emptyMessage": {"input": [], "expected": []},
        "zeroByte": {"input": [0], "expected": [0, 0]},
    }
    contract_matches = all(
        contract_trace[name]["input"] == expected["input"]
        and contract_trace[name]["expected"] == expected["expected"]
        and contract_trace[name]["actual"] == expected["expected"]
        for name, expected in expected_contract.items()
    )
    tests_for_anchor_check = [f"IntergalacticTransmission test cases.{name}" for name in executed_paths]
    anchors_present = all(
        any(anchor in expanded for expanded in tests_for_anchor_check)
        for anchor in ANCHORS
    )

    assertions = {
        "learner_stub_unsolved": stub_unsolved,
        "learner_hashes_unchanged": (
            before == after_trace == after_all
            and all(
                result["working_tree_hashes_unchanged"]
                for result in (reference_run, assertion_failure, zero_test_run, nonzero_child, learner_stub)
            )
        ),
        "all_enabled_tests_pass": (
            reference_run["executed"]
            and reference_run["returncode"] == 0
            and reference_run["total_count"] == expected_test_count
            and reference_run["failed_count"] == 0
            and reference_run["skipped_count"] == 0
            and anchors_present
        ),
        "contract_examples_match": contract_matches,
        "assertion_failure_rejected": (
            assertion_failure["returncode"] != 0 and assertion_failure["failed_count"] > 0
        ),
        "zero_test_run_rejected": zero_test_run["returncode"] != 0 and zero_test_run["total_count"] == 0,
        "nonzero_child_exit_rejected": nonzero_child["returncode"] != 0,
        "learner_stub_rejected": learner_stub["returncode"] != 0 and learner_stub["failed_count"] > 0,
    }
    evidence = {
        "task_id": "R09-T040",
        "exercise": "exercises/practice/intergalactic-transmission",
        "tool_versions": get_tool_versions(),
        "expected_enabled_test_count": expected_test_count,
        "contract_scope": (
            "These rows cover the named valid byte-sequence cases only; no extra coercion, "
            "ordering, or error behavior is specified for out-of-contract inputs."
        ),
        "contract_cases": contract_trace,
        "anchors": list(ANCHORS),
        "learner_hashes": {"before": before, "after": after_all, "unchanged": before == after_all},
        "reference_run": reference_run,
        "failure_mode_checks": {
            "assertion_failure": assertion_failure,
            "zero_test_run": zero_test_run,
            "nonzero_child_exit": nonzero_child,
            "learner_stub": learner_stub,
        },
        "assertions": assertions,
        "exit_code": 0 if all(assertions.values()) else 1,
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
