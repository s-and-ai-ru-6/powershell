#!/usr/bin/env python3
"""Isolated Pester runner and verification suite for exercises/practice/alphametics."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "alphametics"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
WORK_DIR = Path(__file__).resolve().parent

NAMED_CASES = [
    "Alphametics test cases.puzzle with three letters",
    "Alphametics test cases.solution must have unique value for each letter",
]


@dataclass
class RunResult:
    name: str
    passed: bool
    exit_code: int
    child_exit_code: int
    total_count: int
    executed_count: int
    passed_count: int
    failed_count: int
    skipped_count: int
    not_run_count: int
    temp_dir_cleaned: bool
    hashes_unchanged: bool
    error: str | None
    tests: list[dict[str, Any]]
    stdout_tail: str
    stderr_tail: str


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_tree(root: Path) -> dict[str, str]:
    """Return a deterministic map of relative POSIX paths to SHA-256 digests."""
    digests: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            digests[rel] = sha256_file(path)
    return digests


def load_exercise_config(config_path: Path) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    files = cfg.get("files", {})
    for key in ("solution", "test", "example"):
        if not files.get(key):
            raise ValueError(f"Missing files.{key} in {config_path}")
    return cfg


def get_tool_versions() -> dict[str, str]:
    versions: dict[str, str] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    try:
        pwsh_ver = subprocess.run(
            ["pwsh", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"],
            capture_output=True,
            text=True,
            check=False,
        )
        versions["pwsh"] = pwsh_ver.stdout.strip() or f"exit:{pwsh_ver.returncode}"
    except OSError as exc:
        versions["pwsh"] = f"error:{exc}"

    try:
        pester_ver = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-Command",
                "(Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1).Version.ToString()",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        versions["pester"] = pester_ver.stdout.strip() or f"exit:{pester_ver.returncode}"
    except OSError as exc:
        versions["pester"] = f"error:{exc}"

    return versions


def build_pwsh_command(
    test_rel_path: str,
    full_name_filter: str | None = None,
    tag_filter: str | None = None,
) -> str:
    escaped_test = test_rel_path.replace("'", "''")
    filter_args = ""
    if full_name_filter:
        escaped_filter = full_name_filter.replace("'", "''")
        filter_args += f" -FullNameFilter '{escaped_filter}'"
    if tag_filter:
        escaped_tag = tag_filter.replace("'", "''")
        filter_args += f" -TagFilter '{escaped_tag}'"

    return f"""
$ErrorActionPreference = 'Stop'
Import-Module Pester
$result = Invoke-Pester -Path './{escaped_test}'{filter_args} -PassThru -Output Detailed
$tests = @($result.Tests | ForEach-Object {{
    [PSCustomObject]@{{
        FullName = $_.ExpandedPath
        Result   = [string]$_.Result
        Skipped  = [bool]$_.Skipped
    }}
}})
$executedCount = [int]$result.PassedCount + [int]$result.FailedCount
$summary = [PSCustomObject]@{{
    TotalCount    = [int]$result.TotalCount
    ExecutedCount = $executedCount
    PassedCount   = [int]$result.PassedCount
    FailedCount   = [int]$result.FailedCount
    SkippedCount  = [int]$result.SkippedCount
    NotRunCount   = [int]$result.NotRunCount
    Tests         = $tests
}}
Write-Output ("PESTER_SUMMARY_JSON::" + ($summary | ConvertTo-Json -Depth 5 -Compress))
if ($result.TotalCount -eq 0 -or $executedCount -eq 0) {{
    Write-Error "Zero tests were executed (TotalCount=$($result.TotalCount), ExecutedCount=$executedCount)."
    exit 2
}}
if ($result.FailedCount -gt 0) {{
    Write-Error "Pester reported $($result.FailedCount) failed test(s)."
    exit 1
}}
exit 0
""".strip()


def parse_pester_summary(stdout: str) -> dict[str, Any] | None:
    marker = "PESTER_SUMMARY_JSON::"
    for line in reversed(stdout.splitlines()):
        if line.startswith(marker):
            payload = line[len(marker) :].strip()
            return json.loads(payload)
    return None


def run_isolated_check(
    name: str,
    *,
    solution_override: str | None = None,
    full_name_filter: str | None = None,
    tag_filter: str | None = None,
) -> RunResult:
    """Copy alphametics into a temp dir, substitute solution, and run Invoke-Pester."""
    cfg = load_exercise_config(CONFIG_PATH)
    solution_rel = cfg["files"]["solution"][0]
    test_rel = cfg["files"]["test"][0]
    example_rel = cfg["files"]["example"][0]

    before_hashes = hash_tree(EXERCISE_DIR)
    temp_path: Path | None = None
    proc_returncode = -1
    stdout = ""
    stderr = ""
    summary: dict[str, Any] | None = None
    error: str | None = None

    try:
        with tempfile.TemporaryDirectory(prefix="alphametics_check_") as tmp_dir:
            temp_path = Path(tmp_dir)
            isolated_exercise = temp_path / "alphametics"
            shutil.copytree(EXERCISE_DIR, isolated_exercise)

            target_solution = isolated_exercise / solution_rel
            if solution_override is not None:
                target_solution.write_text(solution_override, encoding="utf-8")
            else:
                source_example = isolated_exercise / example_rel
                if not source_example.is_file():
                    raise FileNotFoundError(f"Reference example not found: {source_example}")
                shutil.copy2(source_example, target_solution)

            ps_cmd = build_pwsh_command(
                test_rel,
                full_name_filter=full_name_filter,
                tag_filter=tag_filter,
            )
            proc = subprocess.run(
                ["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                cwd=isolated_exercise,
                capture_output=True,
                text=True,
                check=False,
            )
            proc_returncode = proc.returncode
            stdout = proc.stdout
            stderr = proc.stderr
            summary = parse_pester_summary(stdout)
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
    finally:
        after_hashes = hash_tree(EXERCISE_DIR)

    temp_cleaned = temp_path is not None and not temp_path.exists()
    hashes_unchanged = before_hashes == after_hashes

    total_count = int(summary.get("TotalCount", 0)) if summary else 0
    executed_count = int(summary.get("ExecutedCount", 0)) if summary else 0
    passed_count = int(summary.get("PassedCount", 0)) if summary else 0
    failed_count = int(summary.get("FailedCount", 0)) if summary else 0
    skipped_count = int(summary.get("SkippedCount", 0)) if summary else 0
    not_run_count = int(summary.get("NotRunCount", 0)) if summary else 0
    tests = list(summary.get("Tests", [])) if summary else []

    if error is None:
        if summary is None:
            error = f"Missing Pester summary output (child exit={proc_returncode})"
        elif proc_returncode != 0:
            error = f"Child process exited with code {proc_returncode}"
        elif total_count == 0 or executed_count == 0:
            error = f"Zero tests executed (TotalCount={total_count}, ExecutedCount={executed_count})"
        elif failed_count > 0:
            error = f"FailedCount == {failed_count} (> 0)"
        elif not hashes_unchanged:
            error = "Learner exercise directory hashes changed!"
        elif not temp_cleaned:
            error = "Temporary directory was not cleaned up!"

    passed = error is None
    exit_code = 0 if passed else (proc_returncode if proc_returncode != 0 else 1)

    return RunResult(
        name=name,
        passed=passed,
        exit_code=exit_code,
        child_exit_code=proc_returncode,
        total_count=total_count,
        executed_count=executed_count,
        passed_count=passed_count,
        failed_count=failed_count,
        skipped_count=skipped_count,
        not_run_count=not_run_count,
        temp_dir_cleaned=temp_cleaned,
        hashes_unchanged=hashes_unchanged,
        error=error,
        tests=tests,
        stdout_tail="\n".join(stdout.splitlines()[-25:]),
        stderr_tail="\n".join(stderr.splitlines()[-15:]),
    )


def verify_stub_still_unsolved() -> dict[str, Any]:
    stub_path = EXERCISE_DIR / "Alphametics.ps1"
    content = stub_path.read_text(encoding="utf-8")
    has_throw = 'Throw "Please implement this function"' in content
    return {
        "path": stub_path.relative_to(REPO_ROOT).as_posix(),
        "sha256": sha256_file(stub_path),
        "is_unsolved_stub": has_throw,
    }


def run_verification_suite() -> int:
    versions = get_tool_versions()
    cfg = load_exercise_config(CONFIG_PATH)
    before_all_hashes = hash_tree(EXERCISE_DIR)
    stub_info = verify_stub_still_unsolved()

    # 1. Real reference run (expected: pass)
    ref_run = run_isolated_check("real_reference")
    named_case_results = {
        t["FullName"]: t["Result"] for t in ref_run.tests if "FullName" in t and "Result" in t
    }
    named_cases_ok = all(named_case_results.get(nc) == "Passed" for nc in NAMED_CASES)

    # 2. Deliberately failing reference run (expected: fail with non-zero exit & FailedCount > 0)
    failing_stub = (
        "function Invoke-Alphametics {\n"
        "    param([string]$Puzzle)\n"
        "    return @{ 'A' = 99 }\n"
        "}\n"
    )
    fail_run = run_isolated_check("deliberate_failure", solution_override=failing_stub)

    # 3. Empty test selection run (expected: fail with non-zero exit & ExecutedCount == 0)
    zero_run = run_isolated_check(
        "zero_test_selection",
        tag_filter="NON_EXISTENT_TAG_R09_T059",
    )

    after_all_hashes = hash_tree(EXERCISE_DIR)
    all_hashes_unchanged = before_all_hashes == after_all_hashes

    assertions = {
        "stub_is_unsolved": stub_info["is_unsolved_stub"],
        "real_reference_passed": ref_run.passed and ref_run.exit_code == 0,
        "real_reference_nonzero_cases": ref_run.total_count > 0 and ref_run.executed_count > 0,
        "named_cases_passed": named_cases_ok,
        "deliberate_failure_caught": (not fail_run.passed)
        and fail_run.exit_code != 0
        and fail_run.failed_count > 0,
        "zero_test_caught": (not zero_run.passed)
        and zero_run.exit_code != 0
        and zero_run.executed_count == 0,
        "temp_dirs_cleaned": ref_run.temp_dir_cleaned
        and fail_run.temp_dir_cleaned
        and zero_run.temp_dir_cleaned,
        "learner_hashes_unchanged": all_hashes_unchanged
        and ref_run.hashes_unchanged
        and fail_run.hashes_unchanged
        and zero_run.hashes_unchanged,
    }
    overall_passed = all(assertions.values())

    report_payload = {
        "task": "R09-T059",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool_versions": versions,
        "config": cfg,
        "stub_verification": stub_info,
        "named_cases_checked": NAMED_CASES,
        "named_case_results": {nc: named_case_results.get(nc) for nc in NAMED_CASES},
        "learner_hashes_before": before_all_hashes,
        "learner_hashes_after": after_all_hashes,
        "runs": {
            "real_reference": asdict(ref_run),
            "deliberate_failure": asdict(fail_run),
            "zero_test_selection": asdict(zero_run),
        },
        "assertions": assertions,
        "overall_passed": overall_passed,
    }

    results_json_path = WORK_DIR / "results.json"
    results_json_path.write_text(json.dumps(report_payload, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# R09-T059 Verification Report",
        "",
        f"- **Timestamp (UTC)**: `{report_payload['timestamp_utc']}`",
        f"- **Overall Passed**: `{overall_passed}`",
        "",
        "## Tool Versions",
        "",
        f"- Python: `{versions.get('python')}`",
        f"- PowerShell (`pwsh`): `{versions.get('pwsh')}`",
        f"- Pester: `{versions.get('pester')}`",
        f"- Platform: `{versions.get('platform')}`",
        "",
        "## Inputs",
        "",
        f"- Config: `exercises/practice/alphametics/.meta/config.json`",
        f"- Solution stub: `{cfg['files']['solution'][0]}` (unsolved: `{stub_info['is_unsolved_stub']}`, sha256: `{stub_info['sha256']}`)",
        f"- Test file: `{cfg['files']['test'][0]}`",
        f"- Reference example: `{cfg['files']['example'][0]}`",
        "",
        "## Expected vs Actual Results",
        "",
        "| Check | Expected | Actual | Exit Code | Total | Executed | Passed | Failed | Skipped | Temp Cleaned | Hashes Unchanged |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
        f"| `real_reference` | Pass (exit 0, Failed=0, Total>0) | {'Pass' if ref_run.passed else 'Fail'} | `{ref_run.exit_code}` | `{ref_run.total_count}` | `{ref_run.executed_count}` | `{ref_run.passed_count}` | `{ref_run.failed_count}` | `{ref_run.skipped_count}` | `{ref_run.temp_dir_cleaned}` | `{ref_run.hashes_unchanged}` |",
        f"| `deliberate_failure` | Fail (exit != 0, Failed>0) | {'Fail' if not fail_run.passed else 'Pass'} | `{fail_run.exit_code}` | `{fail_run.total_count}` | `{fail_run.executed_count}` | `{fail_run.passed_count}` | `{fail_run.failed_count}` | `{fail_run.skipped_count}` | `{fail_run.temp_dir_cleaned}` | `{fail_run.hashes_unchanged}` |",
        f"| `zero_test_selection` | Fail (exit != 0, Total==0) | {'Fail' if not zero_run.passed else 'Pass'} | `{zero_run.exit_code}` | `{zero_run.total_count}` | `{zero_run.executed_count}` | `{zero_run.passed_count}` | `{zero_run.failed_count}` | `{zero_run.skipped_count}` | `{zero_run.temp_dir_cleaned}` | `{zero_run.hashes_unchanged}` |",
        "",
        "## Named Cases (Reference Run)",
        "",
    ]
    for nc in NAMED_CASES:
        md_lines.append(f"- `{nc}`: `{named_case_results.get(nc, 'Missing')}`")

    md_lines.extend(["", "## Assertions", ""])
    for k, v in assertions.items():
        md_lines.append(f"- `{k}`: `{v}`")

    (WORK_DIR / "report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(
        f"real_reference: passed={ref_run.passed} exit={ref_run.exit_code} "
        f"total={ref_run.total_count} executed={ref_run.executed_count} "
        f"passed_count={ref_run.passed_count} failed={ref_run.failed_count} "
        f"skipped={ref_run.skipped_count}"
    )
    print(
        f"deliberate_failure: passed={fail_run.passed} exit={fail_run.exit_code} "
        f"failed={fail_run.failed_count}"
    )
    print(
        f"zero_test_selection: passed={zero_run.passed} exit={zero_run.exit_code} "
        f"total={zero_run.total_count}"
    )
    print(f"overall_passed={overall_passed}")

    return 0 if overall_passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated alphametics Pester runner")
    parser.add_argument(
        "--mode",
        choices=("suite", "reference"),
        default="suite",
        help="Run the full verification suite (default) or only the reference check.",
    )
    parser.add_argument(
        "--filter",
        default=None,
        help="Optional -FullNameFilter passed to Invoke-Pester in reference mode.",
    )
    args = parser.parse_args()

    if args.mode == "reference":
        res = run_isolated_check("reference", full_name_filter=args.filter)
        print(
            f"reference: passed={res.passed} exit={res.exit_code} "
            f"total={res.total_count} executed={res.executed_count} "
            f"passed_count={res.passed_count} failed={res.failed_count} "
            f"skipped={res.skipped_count} hashes_unchanged={res.hashes_unchanged} "
            f"temp_cleaned={res.temp_dir_cleaned}"
        )
        if res.error:
            print(f"error: {res.error}", file=sys.stderr)
        return res.exit_code

    return run_verification_suite()


if __name__ == "__main__":
    sys.exit(main())
