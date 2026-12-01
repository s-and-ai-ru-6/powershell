#!/usr/bin/env python3
"""Assignment verification script for R09-T042 (armstrong-numbers)."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises/practice/armstrong-numbers"
TOOLS_CHECK = REPO_ROOT / "tools/course_checks/r09-t042.py"
EVIDENCE_PATH = Path(__file__).resolve().parent / "results.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def get_tool_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {
        "python3": platform.python_version(),
        "pwsh": None,
        "configlet": None,
    }
    pwsh = shutil.which("pwsh")
    if pwsh:
        proc = subprocess.run([pwsh, "--version"], capture_output=True, text=True)
        versions["pwsh"] = proc.stdout.strip() or proc.stderr.strip()
    configlet = REPO_ROOT / "bin/configlet"
    if configlet.exists():
        proc = subprocess.run([str(configlet), "--version"], capture_output=True, text=True)
        versions["configlet"] = proc.stdout.strip() or proc.stderr.strip()
    return versions


def run_check_on(ex_dir: Path) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(TOOLS_CHECK), "--exercise-dir", str(ex_dir)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError:
        parsed = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, parsed


def verify_failure_modes() -> dict[str, Any]:
    """Verify non-zero exit codes on assertion failure, zero-test run, child syntax error, and stub."""
    results: dict[str, Any] = {}
    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t042_neg_"))
    try:
        # 1. Assertion failure (deliberately wrong reference)
        fail_dir = tmp_root / "assertion_failure"
        shutil.copytree(EXERCISE_DIR, fail_dir)
        (fail_dir / ".meta/ArmstrongNumbers.example.ps1").write_text(
            "Function Invoke-ArmstrongNumbers { param([Int64]$Number) return $false }\n",
            encoding="utf-8",
        )
        rc, out = run_check_on(fail_dir)
        results["assertion_failure"] = {
            "exit_code": rc,
            "failed_count": out.get("pester", {}).get("failed_count"),
            "total_count": out.get("pester", {}).get("total_count"),
            "rejected_nonzero": rc != 0 and out.get("pester", {}).get("failed_count", 0) > 0,
        }

        # 2. Zero-test run (empty Pester block)
        zero_dir = tmp_root / "zero_tests"
        shutil.copytree(EXERCISE_DIR, zero_dir)
        (zero_dir / "ArmstrongNumbers.tests.ps1").write_text(
            'BeforeAll { . "./ArmstrongNumbers.ps1" }\nDescribe "Empty" { }\n',
            encoding="utf-8",
        )
        rc, out = run_check_on(zero_dir)
        results["zero_test_run"] = {
            "exit_code": rc,
            "total_count": out.get("pester", {}).get("total_count"),
            "rejected_nonzero": rc != 0 and out.get("pester", {}).get("total_count") == 0,
        }

        # 3. Non-zero child exit (invalid PowerShell syntax in example)
        err_dir = tmp_root / "nonzero_child"
        shutil.copytree(EXERCISE_DIR, err_dir)
        (err_dir / ".meta/ArmstrongNumbers.example.ps1").write_text(
            "Function Invoke-ArmstrongNumbers { throw 'boom' \n",
            encoding="utf-8",
        )
        rc, out = run_check_on(err_dir)
        results["nonzero_child_exit"] = {
            "exit_code": rc,
            "child_returncode": out.get("pester", {}).get("returncode"),
            "rejected_nonzero": rc != 0 and out.get("pester", {}).get("returncode") != 0,
        }

        # 4. Learner stub fails when tested as solution
        stub_dir = tmp_root / "learner_stub"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        shutil.copyfile(stub_dir / "ArmstrongNumbers.ps1", stub_dir / ".meta/ArmstrongNumbers.example.ps1")
        rc, out = run_check_on(stub_dir)
        results["learner_stub_fails"] = {
            "exit_code": rc,
            "failed_count": out.get("pester", {}).get("failed_count"),
            "rejected_nonzero": rc != 0 and out.get("pester", {}).get("failed_count", 0) > 0,
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
    return results


def main() -> int:
    sol_path = EXERCISE_DIR / "ArmstrongNumbers.ps1"
    test_path = EXERCISE_DIR / "ArmstrongNumbers.tests.ps1"
    sol_before = sha256_file(sol_path)
    test_before = sha256_file(test_path)

    rc, check_output = run_check_on(EXERCISE_DIR)
    failure_modes = verify_failure_modes()

    sol_after = sha256_file(sol_path)
    test_after = sha256_file(test_path)
    hashes_preserved = sol_before == sol_after and test_before == test_after

    all_neg_ok = all(item["rejected_nonzero"] for item in failure_modes.values())
    final_exit = 0 if (rc == 0 and hashes_preserved and all_neg_ok) else 1

    evidence = {
        "task_id": "R09-T042",
        "command": [sys.executable, str(TOOLS_CHECK.relative_to(REPO_ROOT))],
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "ArmstrongNumbers.ps1": {"before": sol_before, "after": sol_after},
            "ArmstrongNumbers.tests.ps1": {"before": test_before, "after": test_after},
            "unchanged": hashes_preserved,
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
            "pester_total_count": 9,
            "pester_failed_count": 0,
            "failure_modes_rejected": True,
        },
        "actual": check_output,
        "failure_modes": failure_modes,
        "exit_code": final_exit,
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return final_exit


if __name__ == "__main__":
    sys.exit(main())
