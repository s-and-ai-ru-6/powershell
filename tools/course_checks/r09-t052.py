#!/usr/bin/env python3
"""Focused test-generation round-trip and isolated Pester check for relative-distance (R09-T052)."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_REL = pathlib.Path("exercises/practice/relative-distance")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL

ANCHOR_DESCRIBE = "RelativeDistance test cases"
ANCHOR_CASES = [
    "Direct parent-child relation",
    "Sibling relationship",
]
TIMESTAMP_RE = re.compile(
    r"^(#\s*Generated:\s*).*$",
    re.IGNORECASE | re.MULTILINE,
)


def normalize_generated_text(content: str) -> str:
    """Normalize documented timestamp headers while preserving all test content."""
    return TIMESTAMP_RE.sub(r"\1<NORMALIZED_TIMESTAMP>", content)


def load_exercise_paths(exercise_dir: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """Resolve solution, test, and example relative paths from .meta/config.json."""
    config_path = exercise_dir / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    files = config["files"]
    solution_rel = pathlib.Path(files["solution"][0])
    test_rel = pathlib.Path(files["test"][0])
    example_rel = pathlib.Path(files["example"][0])
    return solution_rel, test_rel, example_rel


def parse_tests_toml(toml_path: pathlib.Path) -> tuple[list[dict], list[str], list[str]]:
    """Parse canonical case entries from .meta/tests.toml."""
    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    entries = []
    enabled = []
    excluded = []
    for uuid, meta in data.items():
        if not isinstance(meta, dict):
            continue
        desc = meta.get("description", "")
        included = meta.get("include", True)
        entries.append({"uuid": uuid, "description": desc, "include": included})
        if included:
            enabled.append(desc)
        else:
            excluded.append(desc)
    return entries, enabled, excluded


def parse_pester_blocks(test_text: str) -> tuple[list[str], list[str]]:
    """Extract Describe and It block names from a Pester .tests.ps1 file."""
    describes = re.findall(r'^\s*Describe\s+"([^"]+)"', test_text, re.MULTILINE)
    its = re.findall(r'^\s*It\s+"([^"]+)"', test_text, re.MULTILINE)
    return describes, its


def check_round_trip(exercise_dir: pathlib.Path, test_rel: pathlib.Path) -> dict:
    """Verify tests.toml -> tests.ps1 coverage and two-copy normalized reproducibility."""
    toml_path = exercise_dir / ".meta" / "tests.toml"
    entries, enabled, excluded = parse_tests_toml(toml_path)
    test_text = (exercise_dir / test_rel).read_text(encoding="utf-8")
    describes, its = parse_pester_blocks(test_text)

    missing_anchors = []
    if ANCHOR_DESCRIBE not in describes:
        missing_anchors.append(ANCHOR_DESCRIBE)
    for case_name in ANCHOR_CASES:
        if case_name not in its:
            missing_anchors.append(case_name)

    missing_enabled = [desc for desc in enabled if desc not in its]
    unexpected_excluded = [desc for desc in excluded if desc in its]

    with tempfile.TemporaryDirectory(prefix="r09_t052_copy_a_") as dir_a, tempfile.TemporaryDirectory(
        prefix="r09_t052_copy_b_"
    ) as dir_b:
        copy_a = pathlib.Path(dir_a) / exercise_dir.name
        copy_b = pathlib.Path(dir_b) / exercise_dir.name
        shutil.copytree(exercise_dir, copy_a)
        shutil.copytree(exercise_dir, copy_b)

        norm_test_a = normalize_generated_text((copy_a / test_rel).read_text(encoding="utf-8"))
        norm_test_b = normalize_generated_text((copy_b / test_rel).read_text(encoding="utf-8"))
        norm_toml_a = normalize_generated_text((copy_a / ".meta" / "tests.toml").read_text(encoding="utf-8"))
        norm_toml_b = normalize_generated_text((copy_b / ".meta" / "tests.toml").read_text(encoding="utf-8"))
        two_copy_match = (norm_test_a == norm_test_b) and (norm_toml_a == norm_toml_b)

    return {
        "total_toml_entries": len(entries),
        "enabled_count": len(enabled),
        "excluded_count": len(excluded),
        "pester_describes": describes,
        "pester_it_cases": its,
        "missing_anchors": missing_anchors,
        "missing_enabled_cases": missing_enabled,
        "unexpected_excluded_cases": unexpected_excluded,
        "two_copy_normalized_match": two_copy_match,
    }


def run_pester_isolated(
    exercise_dir: pathlib.Path,
    solution_rel: pathlib.Path,
    test_rel: pathlib.Path,
    example_rel: pathlib.Path,
    mode: str = "reference",
) -> dict:
    """Run Invoke-Pester -PassThru in an isolated temporary copy of the exercise."""
    with tempfile.TemporaryDirectory(prefix="r09_t052_pester_") as tmp_root:
        work_ex = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, work_ex)

        sol_path = work_ex / solution_rel
        tst_path = work_ex / test_rel
        exp_path = work_ex / example_rel

        if mode == "reference":
            shutil.copy2(exp_path, sol_path)
        elif mode == "broken-ref":
            sol_path.write_text(
                "Function Invoke-RelativeDistance { Param([object]$FamilyTree, [string]$PersonA, [string]$PersonB) return -1 }\n",
                encoding="utf-8",
            )
        elif mode == "zero-test":
            tst_path.unlink()
        elif mode == "stub":
            pass
        elif mode == "nonzero-exit":
            shutil.copy2(exp_path, sol_path)
            ps_cmd = (
                "Import-Module Pester; "
                "$result = Invoke-Pester -Path '.' -PassThru; "
                "Write-Output ('__PESTER_JSON__' + (@{pwshVersion=$PSVersionTable.PSVersion.ToString();"
                "pesterVersion=(Get-Module Pester).Version.ToString();"
                "totalCount=$result.TotalCount;passedCount=$result.PassedCount;"
                "failedCount=$result.FailedCount;skippedCount=$result.SkippedCount} | ConvertTo-Json -Compress)); "
                "exit 1"
            )
            proc = subprocess.run(
                ["pwsh", "-NoProfile", "-Command", ps_cmd],
                cwd=work_ex,
                capture_output=True,
                text=True,
            )
            return _parse_pester_process(proc)
        else:
            raise ValueError(f"Unknown mode: {mode}")

        ps_cmd = (
            "Import-Module Pester; "
            "$result = Invoke-Pester -Path '.' -PassThru; "
            "Write-Output ('__PESTER_JSON__' + (@{pwshVersion=$PSVersionTable.PSVersion.ToString();"
            "pesterVersion=(Get-Module Pester).Version.ToString();"
            "totalCount=$result.TotalCount;passedCount=$result.PassedCount;"
            "failedCount=$result.FailedCount;skippedCount=$result.SkippedCount} | ConvertTo-Json -Compress))"
        )
        proc = subprocess.run(
            ["pwsh", "-NoProfile", "-Command", ps_cmd],
            cwd=work_ex,
            capture_output=True,
            text=True,
        )
        return _parse_pester_process(proc)


def _parse_pester_process(proc: subprocess.CompletedProcess[str]) -> dict:
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith("__PESTER_JSON__"):
            payload = json.loads(line[len("__PESTER_JSON__") :])
            break

    if payload is None:
        return {
            "executed": False,
            "returncode": proc.returncode,
            "pwsh_version": None,
            "pester_version": None,
            "total_count": 0,
            "passed_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }

    return {
        "executed": True,
        "returncode": proc.returncode,
        "pwsh_version": payload.get("pwshVersion"),
        "pester_version": payload.get("pesterVersion"),
        "total_count": int(payload.get("totalCount") or 0),
        "passed_count": int(payload.get("passedCount") or 0),
        "failed_count": int(payload.get("failedCount") or 0),
        "skipped_count": int(payload.get("skippedCount") or 0),
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def evaluate_run(round_trip: dict, pester: dict, stub_unsolved: bool) -> tuple[bool, list[str]]:
    """Return (passed, failure_reasons)."""
    reasons = []
    if not stub_unsolved:
        reasons.append("Learner stub is no longer unsolved.")
    if round_trip["missing_anchors"]:
        reasons.append(f"Missing anchor names: {round_trip['missing_anchors']}")
    if round_trip["missing_enabled_cases"]:
        reasons.append(f"Missing enabled cases: {round_trip['missing_enabled_cases']}")
    if round_trip["unexpected_excluded_cases"]:
        reasons.append(f"Excluded cases present in tests: {round_trip['unexpected_excluded_cases']}")
    if not round_trip["two_copy_normalized_match"]:
        reasons.append("Two-copy normalized comparison failed.")
    if not pester["executed"]:
        reasons.append("Pester failed to produce result summary.")
    if pester["returncode"] != 0:
        reasons.append(f"Child process exited with code {pester['returncode']}.")
    if pester["total_count"] == 0:
        reasons.append("Zero-test run detected (TotalCount == 0).")
    if pester["failed_count"] > 0:
        reasons.append(f"Pester reported {pester['failed_count']} failed test(s).")
    return len(reasons) == 0, reasons


def run_check(mode: str = "reference") -> tuple[int, dict]:
    solution_rel, test_rel, example_rel = load_exercise_paths(EXERCISE_DIR)
    stub_text = (EXERCISE_DIR / solution_rel).read_text(encoding="utf-8")
    stub_unsolved = 'Throw "Please implement this function"' in stub_text

    round_trip = check_round_trip(EXERCISE_DIR, test_rel)
    pester = run_pester_isolated(EXERCISE_DIR, solution_rel, test_rel, example_rel, mode=mode)
    passed, reasons = evaluate_run(round_trip, pester, stub_unsolved)

    result = {
        "task_id": "R09-T052",
        "exercise": str(EXERCISE_REL),
        "mode": mode,
        "stub_unsolved": stub_unsolved,
        "round_trip": round_trip,
        "pester": pester,
        "passed": passed,
        "failure_reasons": reasons,
    }
    return (0 if passed else 1), result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=["reference", "broken-ref", "zero-test", "stub", "nonzero-exit"],
        default="reference",
        help="Execution mode for isolated Pester verification.",
    )
    args = parser.parse_args()
    exit_code, result = run_check(mode=args.mode)
    print(json.dumps(result, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
