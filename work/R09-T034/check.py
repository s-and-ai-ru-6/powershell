#!/usr/bin/env python3
"""Isolated verification harness for exercises/practice/flatten-array (R09-T034)."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any


TASK_ID = "R09-T034"
EXERCISE_REL = Path("exercises/practice/flatten-array")
NAMED_ANCHORS = (
    "flatten array test cases",
    "empty",
    "no nesting",
)
PESTER_START_MARKER = "__PESTER_JSON_START__"
PESTER_END_MARKER = "__PESTER_JSON_END__"
CASES_START_MARKER = "__CASES_JSON_START__"
CASES_END_MARKER = "__CASES_JSON_END__"
API_START_MARKER = "__API_JSON_START__"
API_END_MARKER = "__API_JSON_END__"


class CheckFailure(RuntimeError):
    """Raised when a verification check or runner guard fails."""


# Canonical PowerShell inputs and expected outputs matching FlattenArray.tests.ps1.
TEST_CASE_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "empty",
        "ps_input": "@()",
        "input_repr": "[]",
        "expected": [],
    },
    {
        "name": "no nesting",
        "ps_input": "@(1, 2, 3)",
        "input_repr": "[1, 2, 3]",
        "expected": [1, 2, 3],
    },
    {
        "name": "flattens a nested array",
        "ps_input": "@(@(@()))",
        "input_repr": "[[[]]]",
        "expected": [],
    },
    {
        "name": "flattens array with just integers present",
        "ps_input": "@(1, @(2, 3, 4, 5, 6, 7), 8)",
        "input_repr": "[1, [2, 3, 4, 5, 6, 7], 8]",
        "expected": [1, 2, 3, 4, 5, 6, 7, 8],
    },
    {
        "name": "5 level nesting",
        "ps_input": "@(0, 2, @(@(2, 3), 8, 100, 4, @(@(@(50)))), -2)",
        "input_repr": "[0, 2, [[2, 3], 8, 100, 4, [[[50]]]], -2]",
        "expected": [0, 2, 2, 3, 8, 100, 4, 50, -2],
    },
    {
        "name": "6 level nesting",
        "ps_input": "@(1, @(2, 3, 4, 5, 6, 7), 8)",
        "input_repr": "[1, [2, 3, 4, 5, 6, 7], 8]",
        "expected": [1, 2, 3, 4, 5, 6, 7, 8],
    },
    {
        "name": "null values are omitted from the final result",
        "ps_input": "@(1, 2, $null)",
        "input_repr": "[1, 2, null]",
        "expected": [1, 2],
    },
    {
        "name": "consecutive null values at the front of the array are omitted from the final result",
        "ps_input": "@($null, $null, 5)",
        "input_repr": "[null, null, 5]",
        "expected": [5],
    },
    {
        "name": "consecutive null values in the middle of the array are omitted from the final result",
        "ps_input": "@(1, $null, $null, 4)",
        "input_repr": "[1, null, null, 4]",
        "expected": [1, 4],
    },
    {
        "name": "6 level nest array with null values",
        "ps_input": "@(0, 2, @(@(2, 3), 8, @(@(100)), $null, @(@($null))), -2)",
        "input_repr": "[0, 2, [[2, 3], 8, [[100]], null, [[null]]], -2]",
        "expected": [0, 2, 2, 3, 8, 100, -2],
    },
    {
        "name": "all values in nested array are null",
        "ps_input": "@($null, @(@(@($null))), $null, $null, @(@($null, $null), $null), $null)",
        "input_repr": "[null, [[[null]]], null, null, [[null, null], null], null]",
        "expected": [],
    },
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_tree_hashes(root: Path) -> dict[str, str]:
    """Capture SHA-256 hashes of every file under root so working-tree immutability can be asserted."""
    hashes: dict[str, str] = {}
    for file_path in sorted(p for p in root.rglob("*") if p.is_file()):
        hashes[str(file_path.relative_to(root))] = sha256_file(file_path)
    return hashes


def extract_between_markers(text: str, start_marker: str, end_marker: str) -> str:
    start_idx = text.find(start_marker)
    end_idx = text.find(end_marker)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise CheckFailure(
            f"Missing expected output markers {start_marker}..{end_marker} in output:\n{text}"
        )
    return text[start_idx + len(start_marker) : end_idx].strip()


def resolve_config_paths(exercise_dir: Path) -> dict[str, Path]:
    """Resolve solution, test, and example relative paths from .meta/config.json."""
    config_path = exercise_dir / ".meta" / "config.json"
    if not config_path.is_file():
        raise CheckFailure(f"Missing config file: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    files_cfg = config.get("files", {})
    resolved: dict[str, Path] = {}
    for key in ("solution", "test", "example"):
        entries = files_cfg.get(key)
        if not isinstance(entries, list) or not entries:
            raise CheckFailure(f"config.json missing non-empty files.{key} list")
        rel = Path(entries[0])
        target = exercise_dir / rel
        if not target.is_file():
            raise CheckFailure(f"Resolved {key} path does not exist: {target}")
        resolved[key] = rel
    return resolved


def parse_tests_toml(toml_path: Path) -> dict[str, Any]:
    """Parse .meta/tests.toml without external dependencies."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    section_re = re.compile(r"^\[([0-9a-fA-F-]+)\]\s*$")
    kv_re = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*(.+?)\s*$")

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
        kv_match = kv_re.match(line)
        if kv_match and current is not None:
            key, val = kv_match.group(1), kv_match.group(2)
            if val == "true":
                current[key] = True
            elif val == "false":
                current[key] = False
            elif val.startswith('"') and val.endswith('"'):
                current[key] = val[1:-1]
            else:
                current[key] = val

    if current is not None:
        entries.append(current)

    enabled = [e for e in entries if e.get("include", True)]
    excluded = [e for e in entries if not e.get("include", True)]
    return {
        "total_entries": len(entries),
        "enabled_count": len(enabled),
        "excluded_count": len(excluded),
        "enabled_descriptions": [e.get("description", "") for e in enabled],
        "excluded_descriptions": [e.get("description", "") for e in excluded],
    }


def run_pwsh(script: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def run_pester_in_temp(
    exercise_dir: Path,
    config_paths: dict[str, Path],
    substitute_example: bool = True,
    override_solution_text: str | None = None,
    override_test_text: str | None = None,
    custom_ps_prelude: str = "",
) -> dict[str, Any]:
    """Copy exercise (including dotfiles) to a temp dir, run Invoke-Pester -PassThru, and validate."""
    with tempfile.TemporaryDirectory(prefix="r09-t034-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)

        # Verify dotfiles were included in the temporary copy.
        for dot_rel in (Path(".meta/config.json"), Path(".meta/tests.toml"), Path(".docs/instructions.md")):
            if not (tmp_exercise / dot_rel).is_file():
                raise CheckFailure(f"Dotfile missing in temporary copy: {dot_rel}")

        solution_path = tmp_exercise / config_paths["solution"]
        example_path = tmp_exercise / config_paths["example"]
        test_path = tmp_exercise / config_paths["test"]

        if override_solution_text is not None:
            solution_path.write_text(override_solution_text, encoding="utf-8")
        elif substitute_example:
            shutil.copy2(example_path, solution_path)

        if override_test_text is not None:
            test_path.write_text(override_test_text, encoding="utf-8")

        ps_script = f"""
$ErrorActionPreference = 'Stop'
{custom_ps_prelude}
$result = Invoke-Pester -PassThru
$summary = [ordered]@{{
    TotalCount   = $result.TotalCount
    PassedCount  = $result.PassedCount
    FailedCount  = $result.FailedCount
    SkippedCount = $result.SkippedCount
    NotRunCount  = $result.NotRunCount
    Result       = [string]$result.Result
    Tests        = @($result.Tests | ForEach-Object {{
        [ordered]@{{
            Name         = $_.Name
            ExpandedName = $_.ExpandedName
            ExpandedPath = $_.ExpandedPath
            Result       = [string]$_.Result
            Passed       = [bool]$_.Passed
        }}
    }})
}}
Write-Output "{PESTER_START_MARKER}"
$summary | ConvertTo-Json -Depth 5 -Compress
Write-Output "{PESTER_END_MARKER}"
"""
        proc = run_pwsh(ps_script, cwd=tmp_exercise)
        if proc.returncode != 0:
            raise CheckFailure(
                f"pwsh exited with non-zero code {proc.returncode}.\n"
                f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
            )

        payload = extract_between_markers(proc.stdout, PESTER_START_MARKER, PESTER_END_MARKER)
        data = json.loads(payload)
        total = int(data.get("TotalCount", 0))
        failed = int(data.get("FailedCount", 0))
        passed = int(data.get("PassedCount", 0))

        if total == 0:
            raise CheckFailure("Zero tests were executed (TotalCount == 0).")
        if failed > 0:
            failed_names = [t.get("ExpandedName") for t in data.get("Tests", []) if not t.get("Passed")]
            raise CheckFailure(f"Pester reported {failed} failed test(s): {failed_names}")
        if passed != total:
            raise CheckFailure(f"Expected PassedCount == TotalCount, got {passed}/{total}.")

        return data


def evaluate_cases_and_api_in_temp(
    exercise_dir: Path,
    config_paths: dict[str, Path],
    impl_text: str,
) -> dict[str, Any]:
    """Run all test case inputs directly against impl_text and inspect public API signature."""
    with tempfile.TemporaryDirectory(prefix="r09-t034-eval-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)
        solution_path = tmp_exercise / config_paths["solution"]
        solution_path.write_text(impl_text, encoding="utf-8")

        ps_lines = [
            "$ErrorActionPreference = 'Stop'",
            f'. "./{config_paths["solution"].as_posix()}"',
            "$cmd = Get-Command Invoke-FlattenArray",
            "$api = [ordered]@{",
            "    Name = $cmd.Name",
            "    CommandType = [string]$cmd.CommandType",
            "    Parameters = [ordered]@{}",
            "}",
            "foreach ($k in ($cmd.Parameters.Keys | Sort-Object)) {",
            "    $api.Parameters[$k] = $cmd.Parameters[$k].ParameterType.FullName",
            "}",
            'Write-Output "' + API_START_MARKER + '"',
            "$api | ConvertTo-Json -Depth 4 -Compress",
            'Write-Output "' + API_END_MARKER + '"',
            "$caseResults = @()",
        ]

        for idx, case in enumerate(TEST_CASE_DEFINITIONS):
            escaped_name = case["name"].replace('"', '`"')
            ps_lines.extend(
                [
                    f"$in{idx} = {case['ps_input']}",
                    f"$out{idx} = Invoke-FlattenArray -Array $in{idx}",
                    f"$type{idx} = if ($null -eq $out{idx}) {{ '<null/AutomationNull>' }} else {{ $out{idx}.GetType().FullName }}",
                    f"$arr{idx} = @($out{idx})",
                    f"$caseResults += [ordered]@{{ name = \"{escaped_name}\"; actual = $arr{idx}; clr_type = $type{idx}; count = $arr{idx}.Count }}",
                ]
            )

        ps_lines.extend(
            [
                'Write-Output "' + CASES_START_MARKER + '"',
                "$caseResults | ConvertTo-Json -Depth 5 -Compress",
                'Write-Output "' + CASES_END_MARKER + '"',
            ]
        )

        proc = run_pwsh("\n".join(ps_lines), cwd=tmp_exercise)
        if proc.returncode != 0:
            raise CheckFailure(
                f"Direct evaluation failed with code {proc.returncode}:\n{proc.stdout}\n{proc.stderr}"
            )

        api_json = extract_between_markers(proc.stdout, API_START_MARKER, API_END_MARKER)
        cases_json = extract_between_markers(proc.stdout, CASES_START_MARKER, CASES_END_MARKER)
        return {
            "api": json.loads(api_json),
            "cases": json.loads(cases_json),
        }


def get_baseline_example_from_git(repo_root: Path, example_repo_rel: Path) -> tuple[str, str]:
    """Load the pre-refactor baseline FlattenArray.example.ps1 from git (origin/main or main)."""
    for ref in ("main", "origin/main"):
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{ref}:{example_repo_rel.as_posix()}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return ref, proc.stdout
    raise CheckFailure(f"Unable to load baseline {example_repo_rel} from git (tried main, origin/main).")


def get_tool_versions(repo_root: Path) -> dict[str, str]:
    ps_proc = run_pwsh(
        "$p = Get-Module -ListAvailable Pester | Select-Object -First 1; "
        "Write-Output ($PSVersionTable.PSVersion.ToString() + '|' + $p.Version.ToString())",
        cwd=repo_root,
    )
    pwsh_ver, pester_ver = "unknown", "unknown"
    if ps_proc.returncode == 0 and "|" in ps_proc.stdout.strip():
        pwsh_ver, pester_ver = [s.strip() for s in ps_proc.stdout.strip().splitlines()[-1].split("|", 1)]

    git_proc = subprocess.run(
        ["git", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "python": platform.python_version(),
        "pwsh": pwsh_ver,
        "pester": pester_ver,
        "git": git_proc.stdout.strip() if git_proc.returncode == 0 else "unknown",
        "os": platform.platform(),
    }


def run_negative_self_tests(exercise_dir: Path, config_paths: dict[str, Path]) -> list[dict[str, Any]]:
    """Verify the harness fails explicitly on zero-test run, non-zero child exit, and assertion failure."""
    results: list[dict[str, Any]] = []

    # 1. Zero-test run
    zero_test_content = 'Describe "empty suite" {\n}\n'
    try:
        run_pester_in_temp(
            exercise_dir,
            config_paths,
            substitute_example=True,
            override_test_text=zero_test_content,
        )
    except CheckFailure as exc:
        if "TotalCount == 0" not in str(exc):
            raise CheckFailure(f"Zero-test guard raised unexpected error: {exc}") from exc
        results.append({"mode": "zero_test_run", "caught": True, "message": str(exc)})
    else:
        raise CheckFailure("Zero-test run unexpectedly passed!")

    # 2. Non-zero child exit
    try:
        run_pester_in_temp(
            exercise_dir,
            config_paths,
            substitute_example=True,
            custom_ps_prelude="exit 2",
        )
    except CheckFailure as exc:
        if "non-zero code 2" not in str(exc):
            raise CheckFailure(f"Non-zero child exit guard raised unexpected error: {exc}") from exc
        results.append({"mode": "nonzero_child_exit", "caught": True, "message": str(exc).splitlines()[0]})
    else:
        raise CheckFailure("Non-zero child exit unexpectedly passed!")

    # 3. Assertion failure
    broken_impl = (
        "Function Invoke-FlattenArray() {\n"
        "    [CmdletBinding()]\n"
        "    Param([System.Object[]]$Array)\n"
        "    return @(999)\n"
        "}\n"
    )
    try:
        run_pester_in_temp(
            exercise_dir,
            config_paths,
            substitute_example=False,
            override_solution_text=broken_impl,
        )
    except CheckFailure as exc:
        if "failed test(s)" not in str(exc):
            raise CheckFailure(f"Assertion failure guard raised unexpected error: {exc}") from exc
        results.append({"mode": "assertion_failure", "caught": True, "message": str(exc)})
    else:
        raise CheckFailure("Broken implementation unexpectedly passed!")

    return results


def verify_learner_stub_unsolved(exercise_dir: Path, config_paths: dict[str, Path]) -> dict[str, Any]:
    """Confirm learner stub is still unsolved and fails all tests in an isolated copy."""
    stub_path = exercise_dir / config_paths["solution"]
    stub_text = stub_path.read_text(encoding="utf-8")
    if 'Throw "Please implement this function"' not in stub_text:
        raise CheckFailure("Learner stub was modified and no longer contains the unimplemented throw.")

    try:
        run_pester_in_temp(exercise_dir, config_paths, substitute_example=False)
    except CheckFailure as exc:
        if "11 failed test(s)" not in str(exc):
            raise CheckFailure(f"Unexpected learner stub failure output: {exc}") from exc
        return {
            "stub_path": str((EXERCISE_REL / config_paths["solution"]).as_posix()),
            "stub_sha256": sha256_file(stub_path),
            "unsolved": True,
            "isolated_stub_run_error": str(exc),
        }
    raise CheckFailure("Learner stub unexpectedly passed Pester tests!")


def render_markdown_report(evidence: dict[str, Any]) -> str:
    pester = evidence["refactored_pester"]
    tools = evidence["tool_versions"]
    lines = [
        f"# Verification Report: {TASK_ID} (`flatten-array`)",
        "",
        f"- **Generated at (UTC)**: {evidence['timestamp_utc']}",
        f"- **Baseline git ref**: `{evidence['baseline_ref']}`",
        f"- **Executed Pester cases**: {pester['PassedCount']}/{pester['TotalCount']} passed (`FailedCount={pester['FailedCount']}`)",
        f"- **Learner stub unsolved**: `{evidence['learner_stub']['unsolved']}` (`sha256={evidence['learner_stub']['stub_sha256']}`)",
        f"- **Before/after output & CLR type agreement**: `{evidence['before_after_match']}`",
        f"- **Public API unchanged**: `{evidence['api_match']}`",
        f"- **Working tree unchanged by check**: `{evidence['working_tree_unchanged']}`",
        "",
        "## Tool Versions",
        f"- Python: `{tools['python']}`",
        f"- PowerShell (`pwsh`): `{tools['pwsh']}`",
        f"- Pester: `{tools['pester']}`",
        f"- Git: `{tools['git']}`",
        "",
        "## Expected vs Actual Results (All Enabled Cases)",
        "",
        "| # | Case | Input | Expected | Actual (Before) | Actual (After) | CLR Type | Pester |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for idx, row in enumerate(evidence["case_comparisons"], start=1):
        lines.append(
            f"| {idx} | {row['name']} | `{row['input']}` | `{row['expected']}` | "
            f"`{row['actual_before']}` | `{row['actual_after']}` | `{row['clr_type_after']}` | {row['pester_result']} |"
        )
    lines.extend(
        [
            "",
            "## Failure-Mode Self-Checks",
            "",
        ]
    )
    for neg in evidence["negative_self_tests"]:
        lines.append(f"- `{neg['mode']}`: caught=`{neg['caught']}` — {neg['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify flatten-array reference refactor (R09-T034).")
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Run all checks without writing results.json or report.md.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / EXERCISE_REL
    work_dir = repo_root / "work" / TASK_ID

    pre_hashes = snapshot_tree_hashes(exercise_dir)
    config_paths = resolve_config_paths(exercise_dir)
    toml_summary = parse_tests_toml(exercise_dir / ".meta" / "tests.toml")

    # 1. Run Pester on refactored reference in an isolated temp copy.
    refactored_pester = run_pester_in_temp(exercise_dir, config_paths, substitute_example=True)
    pester_tests = refactored_pester.get("Tests", [])
    executed_names = [t.get("ExpandedName") for t in pester_tests]
    expanded_paths = [t.get("ExpandedPath") for t in pester_tests]

    if not any(NAMED_ANCHORS[0] in path for path in expanded_paths):
        raise CheckFailure(f"Named anchor Describe block '{NAMED_ANCHORS[0]}' not found in executed tests.")
    for anchor_it in NAMED_ANCHORS[1:]:
        if anchor_it not in executed_names:
            raise CheckFailure(f"Named anchor case '{anchor_it}' not found in executed tests.")

    if len(TEST_CASE_DEFINITIONS) != toml_summary["enabled_count"]:
        raise CheckFailure(
            f"Expected {toml_summary['enabled_count']} enabled cases from tests.toml, got {len(TEST_CASE_DEFINITIONS)}."
        )

    # 2. Load baseline from git and run baseline Pester + direct case & API comparisons.
    example_repo_rel = EXERCISE_REL / config_paths["example"]
    baseline_ref, baseline_text = get_baseline_example_from_git(repo_root, example_repo_rel)
    refactored_text = (exercise_dir / config_paths["example"]).read_text(encoding="utf-8")

    baseline_pester = run_pester_in_temp(
        exercise_dir,
        config_paths,
        substitute_example=False,
        override_solution_text=baseline_text,
    )
    before_eval = evaluate_cases_and_api_in_temp(exercise_dir, config_paths, baseline_text)
    after_eval = evaluate_cases_and_api_in_temp(exercise_dir, config_paths, refactored_text)

    api_match = before_eval["api"] == after_eval["api"]
    if not api_match:
        raise CheckFailure(f"Public API mismatch: before={before_eval['api']} after={after_eval['api']}")

    case_comparisons: list[dict[str, Any]] = []
    pester_by_name = {t["ExpandedName"]: t for t in pester_tests}
    before_by_name = {c["name"]: c for c in before_eval["cases"]}
    after_by_name = {c["name"]: c for c in after_eval["cases"]}

    before_after_match = True
    for case_def in TEST_CASE_DEFINITIONS:
        cname = case_def["name"]
        b_case = before_by_name.get(cname)
        a_case = after_by_name.get(cname)
        p_case = pester_by_name.get(cname)
        if b_case is None or a_case is None or p_case is None:
            raise CheckFailure(f"Missing evaluation result for case '{cname}'")

        actual_before = b_case["actual"] if b_case["actual"] is not None else []
        actual_after = a_case["actual"] if a_case["actual"] is not None else []
        if actual_before != case_def["expected"]:
            raise CheckFailure(
                f"Baseline output mismatch for '{cname}': expected {case_def['expected']}, got {actual_before}"
            )
        if actual_after != case_def["expected"]:
            raise CheckFailure(
                f"Refactored output mismatch for '{cname}': expected {case_def['expected']}, got {actual_after}"
            )
        if actual_before != actual_after or b_case["clr_type"] != a_case["clr_type"]:
            before_after_match = False
            raise CheckFailure(
                f"Before/after disagreement on '{cname}': before={b_case}, after={a_case}"
            )

        case_comparisons.append(
            {
                "name": cname,
                "input": case_def["input_repr"],
                "ps_input": case_def["ps_input"],
                "expected": case_def["expected"],
                "actual_before": actual_before,
                "actual_after": actual_after,
                "clr_type_before": b_case["clr_type"],
                "clr_type_after": a_case["clr_type"],
                "pester_result": p_case["Result"],
            }
        )

    # 3. Verify learner stub remains unsolved & fails in isolation.
    learner_stub = verify_learner_stub_unsolved(exercise_dir, config_paths)

    # 4. Verify failure modes (zero-test run, non-zero exit, assertion failure).
    negative_self_tests = run_negative_self_tests(exercise_dir, config_paths)

    # 5. Verify working tree remained untouched throughout check execution.
    post_hashes = snapshot_tree_hashes(exercise_dir)
    working_tree_unchanged = pre_hashes == post_hashes
    if not working_tree_unchanged:
        raise CheckFailure("Working tree under exercises/practice/flatten-array was modified during check!")

    evidence = {
        "task_id": TASK_ID,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "baseline_ref": baseline_ref,
        "resolved_config_paths": {k: v.as_posix() for k, v in config_paths.items()},
        "tests_toml_summary": toml_summary,
        "named_anchors": list(NAMED_ANCHORS),
        "tool_versions": get_tool_versions(repo_root),
        "refactored_pester": refactored_pester,
        "baseline_pester_counts": {
            "TotalCount": baseline_pester["TotalCount"],
            "PassedCount": baseline_pester["PassedCount"],
            "FailedCount": baseline_pester["FailedCount"],
        },
        "api_before": before_eval["api"],
        "api_after": after_eval["api"],
        "api_match": api_match,
        "before_after_match": before_after_match,
        "case_comparisons": case_comparisons,
        "learner_stub": learner_stub,
        "negative_self_tests": negative_self_tests,
        "working_tree_unchanged": working_tree_unchanged,
    }

    if not args.no_write:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (work_dir / "report.md").write_text(render_markdown_report(evidence), encoding="utf-8")

    print(
        f"[{TASK_ID}] PASS: executed={refactored_pester['TotalCount']} "
        f"passed={refactored_pester['PassedCount']} failed={refactored_pester['FailedCount']} | "
        f"before_after_match={before_after_match} | api_match={api_match} | "
        f"stub_unsolved={learner_stub['unsolved']} | negative_checks={len(negative_self_tests)}/3"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckFailure as err:
        print(f"[{TASK_ID}] FAIL: {err}", file=sys.stderr)
        sys.exit(1)
