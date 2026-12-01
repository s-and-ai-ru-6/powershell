#!/usr/bin/env python3
"""Assignment verification harness for R09-T052 (relative-distance test-generation round trip)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "relative-distance"
TOOLS_CHECK = REPO_ROOT / "tools" / "course_checks" / "r09-t052.py"
EVIDENCE_PATH = REPO_ROOT / "work" / "R09-T052" / "results.json"


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_tool_versions() -> dict:
    pwsh_ver = subprocess.run(
        ["pwsh", "--version"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()

    pester_ver = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-Command",
            "(Get-Module -ListAvailable Pester | Select-Object -First 1).Version.ToString()",
        ],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()

    configlet_bin = REPO_ROOT / "bin" / "configlet"
    configlet_ver = None
    if configlet_bin.exists():
        proc = subprocess.run([str(configlet_bin), "--version"], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            configlet_ver = proc.stdout.strip()

    return {
        "python3": sys.version.split()[0],
        "pwsh": pwsh_ver,
        "pester": pester_ver,
        "configlet": configlet_ver,
    }


def run_mode(mode: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(TOOLS_CHECK), "--mode", mode],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
    return proc.returncode, payload


def main() -> int:
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    sol_file = EXERCISE_DIR / "RelativeDistance.ps1"
    tst_file = EXERCISE_DIR / "RelativeDistance.tests.ps1"

    sol_before = sha256_file(sol_file)
    tst_before = sha256_file(tst_file)

    ref_rc, ref_payload = run_mode("reference")
    broken_rc, broken_payload = run_mode("broken-ref")
    zero_rc, zero_payload = run_mode("zero-test")
    nonzero_rc, nonzero_payload = run_mode("nonzero-exit")
    stub_rc, stub_payload = run_mode("stub")

    sol_after = sha256_file(sol_file)
    tst_after = sha256_file(tst_file)
    hashes_unchanged = (sol_before == sol_after) and (tst_before == tst_after)

    failure_modes = {
        "assertion_failure": {
            "exit_code": broken_rc,
            "failed_count": broken_payload.get("pester", {}).get("failed_count"),
            "total_count": broken_payload.get("pester", {}).get("total_count"),
            "rejected_nonzero": broken_rc != 0,
        },
        "zero_test_run": {
            "exit_code": zero_rc,
            "total_count": zero_payload.get("pester", {}).get("total_count"),
            "rejected_nonzero": zero_rc != 0,
        },
        "nonzero_child_exit": {
            "exit_code": nonzero_rc,
            "child_returncode": nonzero_payload.get("pester", {}).get("returncode"),
            "rejected_nonzero": nonzero_rc != 0,
        },
        "learner_stub_fails": {
            "exit_code": stub_rc,
            "failed_count": stub_payload.get("pester", {}).get("failed_count"),
            "rejected_nonzero": stub_rc != 0,
        },
    }

    all_failure_modes_rejected = all(item["rejected_nonzero"] for item in failure_modes.values())
    all_ok = (
        ref_rc == 0
        and hashes_unchanged
        and ref_payload.get("stub_unsolved") is True
        and ref_payload.get("round_trip", {}).get("two_copy_normalized_match") is True
        and ref_payload.get("pester", {}).get("total_count", 0) == 7
        and ref_payload.get("pester", {}).get("failed_count", 1) == 0
        and all_failure_modes_rejected
    )

    evidence = {
        "task_id": "R09-T052",
        "command": [sys.executable, str(TOOLS_CHECK.relative_to(REPO_ROOT))],
        "tool_versions": get_tool_versions(),
        "inputs": {
            "exercise": "exercises/practice/relative-distance",
            "config_json": "exercises/practice/relative-distance/.meta/config.json",
            "tests_toml": "exercises/practice/relative-distance/.meta/tests.toml",
            "test_file": "exercises/practice/relative-distance/RelativeDistance.tests.ps1",
            "example_file": "exercises/practice/relative-distance/.meta/RelativeDistance.example.ps1",
            "anchor_describe": "RelativeDistance test cases",
            "anchor_cases": [
                "Direct parent-child relation",
                "Sibling relationship",
            ],
        },
        "learner_hashes": {
            "RelativeDistance.ps1": {"before": sol_before, "after": sol_after},
            "RelativeDistance.tests.ps1": {"before": tst_before, "after": tst_after},
            "unchanged": hashes_unchanged,
        },
        "expected": {
            "stub_unsolved": True,
            "hashes_unchanged": True,
            "missing_anchors": [],
            "missing_enabled_cases": [],
            "unexpected_excluded_cases": [],
            "two_copy_normalized_match": True,
            "pester_executed": True,
            "pester_returncode": 0,
            "pester_total_count": 7,
            "pester_failed_count": 0,
            "failure_modes_rejected": True,
        },
        "actual": ref_payload,
        "failure_modes": failure_modes,
        "exit_code": 0 if all_ok else 1,
    }

    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
