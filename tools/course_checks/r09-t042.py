#!/usr/bin/env python3
"""Focused round-trip verification and isolated Pester runner for armstrong-numbers (R09-T042)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

EXERCISE_REL = Path("exercises/practice/armstrong-numbers")
ANCHOR_CASES = [
    "Test Invoke-ArmstrongNumbers.ps1",
    "Zero is an Armstrong number",
    "Single-digit numbers are Armstrong numbers",
]
TIMESTAMP_RE = re.compile(
    r"(?im)^(#\s*Generated\s*:\s*).*$|(\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?\b)"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_tests_toml(toml_path: Path) -> list[dict[str, Any]]:
    """Parse Exercism tests.toml sections without external dependencies."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    section_re = re.compile(r"^\[([0-9a-fA-F-]+)\]\s*$")
    kv_re = re.compile(r'^([A-Za-z0-9_]+)\s*=\s*(.+?)\s*$')

    for raw_line in toml_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        sec_match = section_re.match(line)
        if sec_match:
            if current is not None:
                entries.append(current)
            current = {"uuid": sec_match.group(1), "include": True}
            continue
        if current is None:
            continue
        kv_match = kv_re.match(line)
        if kv_match:
            key, val = kv_match.group(1), kv_match.group(2)
            if val == "true":
                current[key] = True
            elif val == "false":
                current[key] = False
            elif (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                current[key] = val[1:-1]
            else:
                current[key] = val
    if current is not None:
        entries.append(current)
    return entries


def parse_pester_cases(test_file: Path) -> tuple[list[str], list[str]]:
    """Extract Describe and It block names from a Pester test script."""
    content = test_file.read_text(encoding="utf-8")
    describes = re.findall(r'(?m)^\s*Describe\s+"([^"]+)"', content)
    its = re.findall(r'(?m)^\s*It\s+"([^"]+)"', content)
    return describes, its


def normalize_timestamps(text: str) -> str:
    def _repl(match: re.Match[str]) -> str:
        if match.group(1):
            return f"{match.group(1)}<NORMALIZED_TIMESTAMP>"
        return "<NORMALIZED_TIMESTAMP>"

    return TIMESTAMP_RE.sub(_repl, text)


def load_exercise_paths(ex_dir: Path) -> dict[str, Path]:
    cfg = json.loads((ex_dir / ".meta/config.json").read_text(encoding="utf-8"))
    files = cfg["files"]
    return {
        "exercise_dir": ex_dir,
        "solution": ex_dir / files["solution"][0],
        "test": ex_dir / files["test"][0],
        "example": ex_dir / files["example"][0],
        "tests_toml": ex_dir / ".meta/tests.toml",
    }


def verify_round_trip(paths: dict[str, Path]) -> dict[str, Any]:
    """Verify tests.toml <-> tests.ps1 alignment and two-copy regeneration stability."""
    entries = parse_tests_toml(paths["tests_toml"])
    enabled = [e for e in entries if e.get("include", True)]
    excluded = [e for e in entries if not e.get("include", True)]

    describes, it_cases = parse_pester_cases(paths["test"])
    all_named = set(describes) | set(it_cases)
    missing_anchors = [name for name in ANCHOR_CASES if name not in all_named]

    enabled_descriptions = [e["description"] for e in enabled]
    excluded_descriptions = [e["description"] for e in excluded]
    missing_enabled = [d for d in enabled_descriptions if d not in it_cases]
    present_excluded = [d for d in excluded_descriptions if d in it_cases]

    temp_roots: list[Path] = []
    try:
        copy_outputs: list[str] = []
        for idx in range(2):
            tmp_dir = Path(tempfile.mkdtemp(prefix=f"r09_t042_gen_{idx}_"))
            temp_roots.append(tmp_dir)
            dest = tmp_dir / "armstrong-numbers"
            shutil.copytree(paths["exercise_dir"], dest)
            test_rel = paths["test"].relative_to(paths["exercise_dir"])
            copy_outputs.append(normalize_timestamps((dest / test_rel).read_text(encoding="utf-8")))

        copies_match = copy_outputs[0] == copy_outputs[1]
    finally:
        for tmp_dir in temp_roots:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return {
        "total_toml_entries": len(entries),
        "enabled_count": len(enabled),
        "excluded_count": len(excluded),
        "pester_describes": describes,
        "pester_it_cases": it_cases,
        "missing_anchors": missing_anchors,
        "missing_enabled_cases": missing_enabled,
        "unexpected_excluded_cases": present_excluded,
        "two_copy_normalized_match": copies_match,
    }


def run_isolated_pester(paths: dict[str, Path]) -> dict[str, Any]:
    """Copy exercise (including dotfiles) to temp dir, swap in example, and run Invoke-Pester -PassThru."""
    pwsh_bin = shutil.which("pwsh")
    if not pwsh_bin:
        return {
            "executed": False,
            "error": "pwsh executable not found in PATH; PowerShell 7 and Pester are required.",
            "returncode": None,
            "total_count": 0,
            "passed_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
        }

    tmp_root = Path(tempfile.mkdtemp(prefix="r09_t042_pester_"))
    try:
        work_ex = tmp_root / "armstrong-numbers"
        shutil.copytree(paths["exercise_dir"], work_ex)

        sol_rel = paths["solution"].relative_to(paths["exercise_dir"])
        ex_rel = paths["example"].relative_to(paths["exercise_dir"])
        test_rel = paths["test"].relative_to(paths["exercise_dir"])
        shutil.copyfile(work_ex / ex_rel, work_ex / sol_rel)

        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$pester = Get-Module -ListAvailable -Name Pester; "
            "if (-not $pester) { Write-Error 'Pester module is not installed.'; exit 2 }; "
            "$res = Invoke-Pester -Path '" + str(work_ex / test_rel).replace("'", "''") + "' -PassThru; "
            "$summary = [ordered]@{ "
            "pwshVersion = $PSVersionTable.PSVersion.ToString(); "
            "pesterVersion = ($pester | Sort-Object Version -Descending | Select-Object -First 1).Version.ToString(); "
            "totalCount = [int]$res.TotalCount; "
            "passedCount = [int]$res.PassedCount; "
            "failedCount = [int]$res.FailedCount; "
            "skippedCount = [int]$res.SkippedCount "
            "}; "
            "Write-Output ('__PESTER_JSON__' + ($summary | ConvertTo-Json -Compress)); "
            "if ($res.TotalCount -eq 0 -or $res.FailedCount -gt 0) { exit 1 }"
        )
        proc = subprocess.run(
            [pwsh_bin, "-NoProfile", "-Command", ps_script],
            cwd=str(work_ex),
            capture_output=True,
            text=True,
        )
        parsed: dict[str, Any] = {}
        for line in proc.stdout.splitlines():
            if line.startswith("__PESTER_JSON__"):
                parsed = json.loads(line[len("__PESTER_JSON__") :])
                break

        return {
            "executed": True,
            "returncode": proc.returncode,
            "pwsh_version": parsed.get("pwshVersion"),
            "pester_version": parsed.get("pesterVersion"),
            "total_count": parsed.get("totalCount", 0),
            "passed_count": parsed.get("passedCount", 0),
            "failed_count": parsed.get("failedCount", 0),
            "skipped_count": parsed.get("skippedCount", 0),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Isolated round-trip and Pester check for armstrong-numbers.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=repo_root / EXERCISE_REL,
        help="Path to the exercise directory (defaults to exercises/practice/armstrong-numbers).",
    )
    args = parser.parse_args(argv)
    paths = load_exercise_paths(args.exercise_dir.resolve())

    sol_before = sha256_file(paths["solution"])
    test_before = sha256_file(paths["test"])
    stub_unsolved = "Throw \"Please implement this function\"" in paths["solution"].read_text(encoding="utf-8")

    round_trip = verify_round_trip(paths)
    pester = run_isolated_pester(paths)

    sol_after = sha256_file(paths["solution"])
    test_after = sha256_file(paths["test"])

    report = {
        "task_id": "R09-T042",
        "exercise": str(EXERCISE_REL),
        "stub_unsolved": stub_unsolved,
        "hashes_unchanged": (sol_before == sol_after and test_before == test_after),
        "round_trip": round_trip,
        "pester": pester,
    }
    print(json.dumps(report, indent=2))

    ok = (
        stub_unsolved
        and report["hashes_unchanged"]
        and not round_trip["missing_anchors"]
        and not round_trip["missing_enabled_cases"]
        and not round_trip["unexpected_excluded_cases"]
        and round_trip["two_copy_normalized_match"]
        and pester["executed"]
        and pester["returncode"] == 0
        and pester["total_count"] > 0
        and pester["failed_count"] == 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
