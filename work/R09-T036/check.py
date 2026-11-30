#!/usr/bin/env python3
"""Isolated verification & approach comparison for exercises/practice/hello-world (R09-T036)."""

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


TASK_ID = "R09-T036"
EXERCISE_REL = Path("exercises/practice/hello-world")
NAMED_ANCHORS = (
    "HelloWorldTest",
    "Outputs: 'Hello, World!'",
)
EXPECTED_OUTPUT = "Hello, World!"

PESTER_START_MARKER = "__PESTER_JSON_START__"
PESTER_END_MARKER = "__PESTER_JSON_END__"
EVAL_START_MARKER = "__EVAL_JSON_START__"
EVAL_END_MARKER = "__EVAL_JSON_END__"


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
        "enabled_cases": enabled,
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
    with tempfile.TemporaryDirectory(prefix="r09-t036-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)

        for dot_rel in (
            Path(".meta/config.json"),
            Path(".meta/tests.toml"),
            Path(".docs/instructions.md"),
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


def evaluate_direct_in_temp(
    exercise_dir: Path,
    config_paths: dict[str, Path],
    impl_text: str,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="r09-t036-eval-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)
        (tmp_exercise / config_paths["solution"]).write_text(impl_text, encoding="utf-8")
        sol_rel = config_paths["solution"].as_posix()

        ps_script = f"""
$ErrorActionPreference = 'Stop'
. "./{sol_rel}"
$out = Get-HelloWorld
$typeName = if ($null -eq $out) {{ '<null>' }} else {{ $out.GetType().FullName }}
$info = [ordered]@{{
    output = $out
    clr_type = $typeName
}}
Write-Output "{EVAL_START_MARKER}"
$info | ConvertTo-Json -Compress
Write-Output "{EVAL_END_MARKER}"
"""
        proc = run_pwsh(ps_script, cwd=tmp_exercise)
        if proc.returncode != 0:
            raise CheckFailure(f"Direct evaluation failed: {proc.stderr}")
        payload = extract_between_markers(proc.stdout, EVAL_START_MARKER, EVAL_END_MARKER)
        return json.loads(payload)


def verify_learner_stub_unsolved(exercise_dir: Path, config_paths: dict[str, Path]) -> dict[str, Any]:
    stub_path = exercise_dir / config_paths["solution"]
    stub_text = stub_path.read_text(encoding="utf-8")
    if 'Return "Goodbye, Mars!"' not in stub_text:
        raise CheckFailure("Learner stub HelloWorld.ps1 was modified and no longer returns 'Goodbye, Mars!'.")

    try:
        run_pester_in_temp(exercise_dir, config_paths, substitute_example=False)
    except CheckFailure as exc:
        if "1 failed test(s)" not in str(exc):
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
    broken_impl = 'function Get-HelloWorld { return "Wrong" }\n'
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
    ref_p = evidence["reference_pester"]
    alt_p = evidence["alternative_pester"]
    tools = evidence["tool_versions"]
    lines = [
        f"# Verification Report: {TASK_ID} (`hello-world`)",
        "",
        f"- **Generated at (UTC)**: {evidence['timestamp_utc']}",
        f"- **Reference Pester run**: {ref_p['PassedCount']}/{ref_p['TotalCount']} passed (`FailedCount={ref_p['FailedCount']}`)",
        f"- **Alternative Pester run**: {alt_p['PassedCount']}/{alt_p['TotalCount']} passed (`FailedCount={alt_p['FailedCount']}`)",
        f"- **Both approaches agree**: `{evidence['approaches_agree']}`",
        f"- **Learner stub unsolved**: `{evidence['learner_stub']['unsolved']}` (`sha256={evidence['learner_stub']['stub_sha256']}`)",
        f"- **Working tree unchanged by check**: `{evidence['working_tree_unchanged']}`",
        "",
        "## Tool Versions",
        f"- Python: `{tools['python']}`",
        f"- PowerShell (`pwsh`): `{tools['pwsh']}`",
        f"- Pester: `{tools['pester']}`",
        f"- Git: `{tools['git']}`",
        "",
        "## Approach Comparison",
        "",
        "| Approach | Implementation | Expected | Actual Output | CLR Type | Pester |",
        "|---|---|---|---|---|---|",
        f"| Reference (direct literal `return`) | `{evidence['resolved_config_paths']['example']}` | `{EXPECTED_OUTPUT}` | `{evidence['reference_eval']['output']}` | `{evidence['reference_eval']['clr_type']}` | {ref_p['Result']} |",
        f"| Alternative (structured parts + `-f` pipeline) | `work/R09-T036/HelloWorld.alt.ps1` | `{EXPECTED_OUTPUT}` | `{evidence['alternative_eval']['output']}` | `{evidence['alternative_eval']['clr_type']}` | {alt_p['Result']} |",
        "",
        "## Failure-Mode Self-Checks",
        "",
    ]
    for neg in evidence["negative_self_tests"]:
        lines.append(f"- `{neg['mode']}`: caught=`{neg['caught']}` — {neg['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify hello-world reference vs alternative (R09-T036).")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing results.json/report.md.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / EXERCISE_REL
    work_dir = repo_root / "work" / TASK_ID
    alt_path = work_dir / "HelloWorld.alt.ps1"
    hints_path = exercise_dir / ".docs" / "hints.md"

    if not alt_path.is_file():
        raise CheckFailure(f"Missing alternative implementation: {alt_path}")
    if not hints_path.is_file():
        raise CheckFailure(f"Missing hints file: {hints_path}")
    if "function Get-HelloWorld" in hints_path.read_text(encoding="utf-8"):
        raise CheckFailure("hints.md should avoid a full solution listing (found 'function Get-HelloWorld').")

    pre_hashes = snapshot_tree_hashes(exercise_dir)
    config_paths = resolve_config_paths(exercise_dir)
    toml_summary = parse_tests_toml(exercise_dir / ".meta" / "tests.toml")

    # 1. Run Pester against maintained reference.
    reference_pester = run_pester_in_temp(exercise_dir, config_paths, substitute_example=True)
    ref_tests = reference_pester.get("Tests", [])
    if not any(NAMED_ANCHORS[0] in t.get("ExpandedPath", "") for t in ref_tests):
        raise CheckFailure(f"Named anchor Describe block '{NAMED_ANCHORS[0]}' not found.")
    if NAMED_ANCHORS[1] not in [t.get("ExpandedName") for t in ref_tests]:
        raise CheckFailure(f"Named anchor case '{NAMED_ANCHORS[1]}' not found.")

    # 2. Run Pester against independently written alternative.
    alt_text = alt_path.read_text(encoding="utf-8")
    alternative_pester = run_pester_in_temp(
        exercise_dir,
        config_paths,
        substitute_example=False,
        override_solution_text=alt_text,
    )

    # 3. Direct output & CLR type agreement.
    ref_text = (exercise_dir / config_paths["example"]).read_text(encoding="utf-8")
    reference_eval = evaluate_direct_in_temp(exercise_dir, config_paths, ref_text)
    alternative_eval = evaluate_direct_in_temp(exercise_dir, config_paths, alt_text)

    if reference_eval["output"] != EXPECTED_OUTPUT:
        raise CheckFailure(f"Reference output mismatch: {reference_eval}")
    if alternative_eval["output"] != EXPECTED_OUTPUT:
        raise CheckFailure(f"Alternative output mismatch: {alternative_eval}")
    approaches_agree = reference_eval == alternative_eval
    if not approaches_agree:
        raise CheckFailure(f"Reference and alternative outputs differ: {reference_eval} vs {alternative_eval}")

    # 4. Learner stub & negative self-tests.
    learner_stub = verify_learner_stub_unsolved(exercise_dir, config_paths)
    negative_self_tests = run_negative_self_tests(exercise_dir, config_paths)

    # 5. Working tree immutability.
    post_hashes = snapshot_tree_hashes(exercise_dir)
    working_tree_unchanged = pre_hashes == post_hashes
    if not working_tree_unchanged:
        raise CheckFailure("Working tree under exercises/practice/hello-world was modified during check!")

    evidence = {
        "task_id": TASK_ID,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "resolved_config_paths": {k: v.as_posix() for k, v in config_paths.items()},
        "tests_toml_summary": toml_summary,
        "named_anchors": list(NAMED_ANCHORS),
        "tool_versions": get_tool_versions(repo_root),
        "reference_pester": reference_pester,
        "alternative_pester": alternative_pester,
        "reference_eval": reference_eval,
        "alternative_eval": alternative_eval,
        "approaches_agree": approaches_agree,
        "learner_stub": learner_stub,
        "negative_self_tests": negative_self_tests,
        "working_tree_unchanged": working_tree_unchanged,
    }

    if not args.no_write:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (work_dir / "report.md").write_text(render_markdown_report(evidence), encoding="utf-8")

    print(
        f"[{TASK_ID}] PASS: ref={reference_pester['PassedCount']}/{reference_pester['TotalCount']} "
        f"alt={alternative_pester['PassedCount']}/{alternative_pester['TotalCount']} | "
        f"approaches_agree={approaches_agree} | stub_unsolved={learner_stub['unsolved']} | "
        f"negative_checks={len(negative_self_tests)}/3"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckFailure as err:
        print(f"[{TASK_ID}] FAIL: {err}", file=sys.stderr)
        sys.exit(1)
