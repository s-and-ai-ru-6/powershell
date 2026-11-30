#!/usr/bin/env python3
"""Isolated verification & micro-example checker for exercises/practice/linked-list (R09-T037)."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any


TASK_ID = "R09-T037"
EXERCISE_REL = Path("exercises/practice/linked-list")
NAMED_ANCHORS = (
    "LinkedList test cases",
    "pop gets element from the list",
    "push/pop respectively add/remove at the end of the list",
)
EXPECTED_MICRO_OUTPUTS = ("7", "True")

PESTER_START_MARKER = "__PESTER_JSON_START__"
PESTER_END_MARKER = "__PESTER_JSON_END__"


class CheckFailure(RuntimeError):
    """Raised when a verification check or runner guard fails."""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_tree_hashes(root: Path) -> dict[str, str]:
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
    return {
        "total_entries": len(entries),
        "enabled_count": len(enabled),
        "enabled_descriptions": [e.get("description", "") for e in enabled],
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
    with tempfile.TemporaryDirectory(prefix="r09-t037-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)

        for dot_rel in (
            Path(".meta/config.json"),
            Path(".meta/tests.toml"),
            Path(".docs/instructions.md"),
            Path(".docs/hints.md"),
        ):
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


def verify_hint_micro_examples(hints_path: Path, cwd: Path) -> list[dict[str, Any]]:
    """Extract the two PowerShell micro-examples and expected outputs from hints.md and assert them."""
    content = hints_path.read_text(encoding="utf-8")
    ps_blocks = re.findall(r"```powershell\n(.*?)\n```", content, flags=re.DOTALL)
    text_blocks = re.findall(r"```text\n(.*?)\n```", content, flags=re.DOTALL)

    if len(ps_blocks) != 2 or len(text_blocks) != 2:
        raise CheckFailure(
            f"Expected 2 powershell and 2 text blocks in {hints_path}, found {len(ps_blocks)} and {len(text_blocks)}."
        )

    results: list[dict[str, Any]] = []
    for idx, (code, expected_text, expected_const) in enumerate(
        zip(ps_blocks, text_blocks, EXPECTED_MICRO_OUTPUTS), start=1
    ):
        expected_clean = expected_text.strip()
        if expected_clean != expected_const:
            raise CheckFailure(
                f"Hint micro-example {idx} expected block '{expected_clean}' != '{expected_const}'."
            )
        proc = run_pwsh(f"$ErrorActionPreference = 'Stop'\n{code}", cwd=cwd)
        if proc.returncode != 0:
            raise CheckFailure(f"Micro-example {idx} failed with code {proc.returncode}: {proc.stderr}")
        actual = proc.stdout.strip()
        if actual != expected_clean:
            raise CheckFailure(
                f"Micro-example {idx} output mismatch: expected '{expected_clean}', got '{actual}'."
            )
        results.append(
            {
                "index": idx,
                "expected": expected_clean,
                "actual": actual,
                "passed": True,
            }
        )
    return results


def verify_learner_stub_unsolved(exercise_dir: Path, config_paths: dict[str, Path]) -> dict[str, Any]:
    stub_path = exercise_dir / config_paths["solution"]
    stub_text = stub_path.read_text(encoding="utf-8")
    if 'Throw "Please implement this class"' not in stub_text:
        raise CheckFailure("Learner stub LinkedList.ps1 was modified and no longer contains the unimplemented throw.")

    try:
        run_pester_in_temp(exercise_dir, config_paths, substitute_example=False)
    except CheckFailure as exc:
        if "24 failed test(s)" not in str(exc):
            raise CheckFailure(f"Unexpected learner stub failure output: {exc}") from exc
        return {
            "stub_path": str((EXERCISE_REL / config_paths["solution"]).as_posix()),
            "stub_sha256": sha256_file(stub_path),
            "unsolved": True,
            "isolated_stub_run_error": str(exc),
        }
    raise CheckFailure("Learner stub unexpectedly passed Pester tests!")


def run_negative_self_tests(exercise_dir: Path, config_paths: dict[str, Path]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    # 1. Zero-test run
    try:
        run_pester_in_temp(
            exercise_dir,
            config_paths,
            substitute_example=True,
            override_test_text='Describe "empty suite" {\n}\n',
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
        "class LinkedList {\n"
        "    [int] $Count = 0\n"
        "    [void] Push([object] $v) {}\n"
        "    [object] Pop() { return -1 }\n"
        "    [void] Unshift([object] $v) {}\n"
        "    [object] Shift() { return -1 }\n"
        "    [void] Delete($v) {}\n"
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


def get_tool_versions(repo_root: Path) -> dict[str, str]:
    ps_proc = run_pwsh(
        "$p = Get-Module -ListAvailable Pester | Select-Object -First 1; "
        "Write-Output ($PSVersionTable.PSVersion.ToString() + '|' + $p.Version.ToString())",
        cwd=repo_root,
    )
    pwsh_ver, pester_ver = "unknown", "unknown"
    if ps_proc.returncode == 0 and "|" in ps_proc.stdout.strip():
        pwsh_ver, pester_ver = [s.strip() for s in ps_proc.stdout.strip().splitlines()[-1].split("|", 1)]

    git_proc = subprocess.run(["git", "--version"], capture_output=True, text=True, check=False)
    return {
        "python": platform.python_version(),
        "pwsh": pwsh_ver,
        "pester": pester_ver,
        "git": git_proc.stdout.strip() if git_proc.returncode == 0 else "unknown",
        "os": platform.platform(),
    }


def render_markdown_report(evidence: dict[str, Any]) -> str:
    pester = evidence["reference_pester"]
    tools = evidence["tool_versions"]
    lines = [
        f"# Verification Report: {TASK_ID} (`linked-list`)",
        "",
        f"- **Generated at (UTC)**: {evidence['timestamp_utc']}",
        f"- **Executed Pester cases**: {pester['PassedCount']}/{pester['TotalCount']} passed (`FailedCount={pester['FailedCount']}`)",
        f"- **Micro-examples verified**: {len(evidence['micro_examples'])}/2 passed",
        f"- **Learner stub unsolved**: `{evidence['learner_stub']['unsolved']}` (`sha256={evidence['learner_stub']['stub_sha256']}`)",
        f"- **Working tree unchanged by check**: `{evidence['working_tree_unchanged']}`",
        "",
        "## Tool Versions",
        f"- Python: `{tools['python']}`",
        f"- PowerShell (`pwsh`): `{tools['pwsh']}`",
        f"- Pester: `{tools['pester']}`",
        f"- Git: `{tools['git']}`",
        "",
        "## Micro-Examples (Extracted from `.docs/hints.md`)",
        "",
        "| # | Expected | Actual | Passed |",
        "|---|---|---|---|",
    ]
    for m in evidence["micro_examples"]:
        lines.append(f"| {m['index']} | `{m['expected']}` | `{m['actual']}` | {m['passed']} |")

    lines.extend(["", "## Expected vs Actual Pester Results", ""])
    for t in pester["Tests"]:
        lines.append(f"- `{t['ExpandedName']}`: `{t['Result']}`")

    lines.extend(["", "## Failure-Mode Self-Checks", ""])
    for neg in evidence["negative_self_tests"]:
        lines.append(f"- `{neg['mode']}`: caught=`{neg['caught']}` — {neg['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify linked-list reference and hint micro-examples (R09-T037).")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing results.json/report.md.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / EXERCISE_REL
    work_dir = repo_root / "work" / TASK_ID
    hints_path = exercise_dir / ".docs" / "hints.md"

    pre_hashes = snapshot_tree_hashes(exercise_dir)
    config_paths = resolve_config_paths(exercise_dir)
    toml_summary = parse_tests_toml(exercise_dir / ".meta" / "tests.toml")

    # 1. Run Pester in isolated temporary copy.
    reference_pester = run_pester_in_temp(exercise_dir, config_paths, substitute_example=True)
    pester_tests = reference_pester.get("Tests", [])
    executed_names = [t.get("ExpandedName") for t in pester_tests]
    expanded_paths = [t.get("ExpandedPath") for t in pester_tests]

    if not any(NAMED_ANCHORS[0] in path for path in expanded_paths):
        raise CheckFailure(f"Named anchor Describe block '{NAMED_ANCHORS[0]}' not found.")
    for anchor_it in NAMED_ANCHORS[1:]:
        if anchor_it not in executed_names:
            raise CheckFailure(f"Named anchor case '{anchor_it}' not found.")

    # 2. Verify both micro-examples extracted from hints.md.
    micro_examples = verify_hint_micro_examples(hints_path, repo_root)

    # 3. Verify learner stub & failure-mode self-checks.
    learner_stub = verify_learner_stub_unsolved(exercise_dir, config_paths)
    negative_self_tests = run_negative_self_tests(exercise_dir, config_paths)

    # 4. Assert working tree was not modified.
    post_hashes = snapshot_tree_hashes(exercise_dir)
    working_tree_unchanged = pre_hashes == post_hashes
    if not working_tree_unchanged:
        raise CheckFailure("Working tree under exercises/practice/linked-list was modified during check!")

    evidence = {
        "task_id": TASK_ID,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "resolved_config_paths": {k: v.as_posix() for k, v in config_paths.items()},
        "tests_toml_summary": toml_summary,
        "named_anchors": list(NAMED_ANCHORS),
        "tool_versions": get_tool_versions(repo_root),
        "reference_pester": reference_pester,
        "micro_examples": micro_examples,
        "learner_stub": learner_stub,
        "negative_self_tests": negative_self_tests,
        "working_tree_unchanged": working_tree_unchanged,
    }

    if not args.no_write:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (work_dir / "report.md").write_text(render_markdown_report(evidence), encoding="utf-8")

    print(
        f"[{TASK_ID}] PASS: executed={reference_pester['TotalCount']} "
        f"passed={reference_pester['PassedCount']} failed={reference_pester['FailedCount']} | "
        f"micro_examples={len(micro_examples)}/2 | stub_unsolved={learner_stub['unsolved']} | "
        f"negative_checks={len(negative_self_tests)}/3"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckFailure as err:
        print(f"[{TASK_ID}] FAIL: {err}", file=sys.stderr)
        sys.exit(1)
