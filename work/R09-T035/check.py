#!/usr/bin/env python3
"""Isolated verification & scaling benchmark for exercises/practice/dot-dsl (R09-T035)."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any


TASK_ID = "R09-T035"
EXERCISE_REL = Path("exercises/practice/dot-dsl")
NAMED_ANCHORS = (
    "DotDsl test cases",
    "empty graph",
    "graph with one node",
)
DOMAIN_SIZES = (100, 400, 1600)
REPETITIONS = 7
STARTUP_REPETITIONS = 5

PESTER_START_MARKER = "__PESTER_JSON_START__"
PESTER_END_MARKER = "__PESTER_JSON_END__"
BENCH_START_MARKER = "__BENCH_JSON_START__"
BENCH_END_MARKER = "__BENCH_JSON_END__"


class CheckFailure(RuntimeError):
    """Raised when a verification check, correctness assertion, or runner guard fails."""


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


def discover_test_cases(test_path: Path) -> list[str]:
    """Extract It block case names from DotDsl.tests.ps1."""
    pattern = re.compile(r'^\s*It\s+"([^"]+)"')
    names: list[str] = []
    for line in test_path.read_text(encoding="utf-8").splitlines():
        match = pattern.match(line)
        if match:
            names.append(match.group(1))
    return names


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
    with tempfile.TemporaryDirectory(prefix="r09-t035-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)

        for dot_rel in (Path(".meta/config.json"), Path(".docs/instructions.md")):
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


def measure_startup_ms(cwd: Path, reps: int = STARTUP_REPETITIONS) -> dict[str, Any]:
    """Measure bare pwsh process startup latency separately from algorithm execution."""
    samples_ms: list[float] = []
    for _ in range(reps):
        t0 = time.perf_counter()
        proc = run_pwsh("", cwd=cwd)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            raise CheckFailure(f"Startup probe failed with code {proc.returncode}")
        samples_ms.append(round(elapsed_ms, 3))
    return {
        "repetitions": reps,
        "samples_ms": samples_ms,
        "median_ms": round(statistics.median(samples_ms), 3),
        "min_ms": min(samples_ms),
        "max_ms": max(samples_ms),
    }


def measure_compile_ms(
    exercise_dir: Path,
    config_paths: dict[str, Path],
    reps: int = STARTUP_REPETITIONS,
) -> dict[str, Any]:
    """Measure script parsing and class compilation time in fresh pwsh processes."""
    samples_ms: list[float] = []
    with tempfile.TemporaryDirectory(prefix="r09-t035-compile-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)
        shutil.copy2(tmp_exercise / config_paths["example"], tmp_exercise / config_paths["solution"])
        sol_rel = config_paths["solution"].as_posix()

        for _ in range(reps):
            ps_script = f"""
$ErrorActionPreference = 'Stop'
$sw = [System.Diagnostics.Stopwatch]::StartNew()
. "./{sol_rel}"
$sw.Stop()
Write-Output ("__COMPILE_MS__=" + [math]::Round($sw.Elapsed.TotalMilliseconds, 3))
"""
            proc = run_pwsh(ps_script, cwd=tmp_exercise)
            if proc.returncode != 0:
                raise CheckFailure(f"Compile probe failed: {proc.stderr}")
            match = re.search(r"__COMPILE_MS__=([0-9.]+)", proc.stdout)
            if not match:
                raise CheckFailure(f"Missing compile timing marker in output:\n{proc.stdout}")
            samples_ms.append(float(match.group(1)))

    return {
        "repetitions": reps,
        "samples_ms": samples_ms,
        "median_ms": round(statistics.median(samples_ms), 3),
        "min_ms": min(samples_ms),
        "max_ms": max(samples_ms),
    }


def expected_counts_for_size(n_total: int) -> dict[str, int]:
    """Compute exact Node, Edge, Attr counts and analytical operation bounds for size n_total."""
    nodes = 0
    edges = 0
    attrs = 0
    switch_checks = 0
    for i in range(n_total):
        if i % 10 == 0:
            attrs += 1
            switch_checks += 3  # Node (false), Edge (false), Attr (true)
        elif i % 3 == 0:
            edges += 1
            switch_checks += 2  # Node (false), Edge (true)
        else:
            nodes += 1
            switch_checks += 1  # Node (true)

    array_copies = (
        nodes * (nodes - 1) // 2
        + edges * (edges - 1) // 2
        + attrs * (attrs - 1) // 2
    )
    return {
        "total_items": n_total,
        "expected_nodes": nodes,
        "expected_edges": edges,
        "expected_attrs": attrs,
        "switch_predicate_checks": switch_checks,
        "array_reallocations": n_total,
        "prior_element_copies": array_copies,
    }


def run_domain_scaling_benchmark(
    exercise_dir: Path,
    config_paths: dict[str, Path],
) -> list[dict[str, Any]]:
    """Measure Graph([object[]] $Data) across 3 domain sizes after correctness assertions."""
    with tempfile.TemporaryDirectory(prefix="r09-t035-bench-") as tmp_root:
        tmp_exercise = Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, tmp_exercise, ignore=None)
        shutil.copy2(tmp_exercise / config_paths["example"], tmp_exercise / config_paths["solution"])
        sol_rel = config_paths["solution"].as_posix()

        sizes_literal = ", ".join(str(s) for s in DOMAIN_SIZES)
        ps_script = f"""
$ErrorActionPreference = 'Stop'
. "./{sol_rel}"

# Assert error behavior on invalid domain item before benchmarking.
$invalidThrew = $false
try {{
    $null = [Graph]::new("invalid")
}} catch {{
    if ($_.Exception.Message -like "*Graph can only contain node, egde or attribute*") {{
        $invalidThrew = $true
    }}
}}
if (-not $invalidThrew) {{ throw "Expected invalid graph item to throw." }}

# Warm up Graph constructor JIT once outside measured repetitions.
$null = [Graph]::new(@([Node]::new("w0"), [Edge]::new("w0", "w1"), [Attr]::new(@{{ k = "v" }})))

$benchResults = @()
foreach ($n in @({sizes_literal})) {{
    $items = New-Object object[] $n
    $expNodes = 0
    $expEdges = 0
    $expAttrs = 0
    for ($i = 0; $i -lt $n; $i++) {{
        if ($i % 10 -eq 0) {{
            $items[$i] = [Attr]::new(@{{ Key = "val$i" }})
            $expAttrs++
        }} elseif ($i % 3 -eq 0) {{
            $items[$i] = [Edge]::new("n$i", "n$($i + 1)")
            $expEdges++
        }} else {{
            $items[$i] = [Node]::new("n$i", @{{ Color = "blue" }})
            $expNodes++
        }}
    }}

    # Assert correctness of output counts and ordering BEFORE recording timing.
    $verify = [Graph]::new($items)
    if ($verify.Nodes.Count -ne $expNodes) {{ throw "Nodes count mismatch for N=$n" }}
    if ($verify.Edges.Count -ne $expEdges) {{ throw "Edges count mismatch for N=$n" }}
    if ($verify.Attrs.Count -ne $expAttrs) {{ throw "Attrs count mismatch for N=$n" }}
    if ($verify.Nodes[0].Name -ne "n1") {{ throw "Unexpected first node name for N=$n" }}
    if ($verify.Edges[0].Source -ne "n3" -or $verify.Edges[0].Target -ne "n4") {{ throw "Unexpected first edge for N=$n" }}

    $samples = @()
    for ($rep = 1; $rep -le {REPETITIONS}; $rep++) {{
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $g = [Graph]::new($items)
        $sw.Stop()
        if ($g.Nodes.Count -ne $expNodes -or $g.Edges.Count -ne $expEdges -or $g.Attrs.Count -ne $expAttrs) {{
            throw "Measured run count mismatch at N=$n rep=$rep"
        }}
        $samples += [math]::Round($sw.Elapsed.TotalMilliseconds, 3)
    }}

    $benchResults += [ordered]@{{
        size = $n
        actual_nodes = $verify.Nodes.Count
        actual_edges = $verify.Edges.Count
        actual_attrs = $verify.Attrs.Count
        samples_ms = $samples
    }}
}}

Write-Output "{BENCH_START_MARKER}"
$benchResults | ConvertTo-Json -Depth 5 -Compress
Write-Output "{BENCH_END_MARKER}"
"""
        proc = run_pwsh(ps_script, cwd=tmp_exercise)
        if proc.returncode != 0:
            raise CheckFailure(
                f"Benchmark execution failed with code {proc.returncode}:\n{proc.stdout}\n{proc.stderr}"
            )

        payload = extract_between_markers(proc.stdout, BENCH_START_MARKER, BENCH_END_MARKER)
        raw_rows = json.loads(payload)
        enriched: list[dict[str, Any]] = []
        for row in raw_rows:
            n_val = int(row["size"])
            expected = expected_counts_for_size(n_val)
            if (
                int(row["actual_nodes"]) != expected["expected_nodes"]
                or int(row["actual_edges"]) != expected["expected_edges"]
                or int(row["actual_attrs"]) != expected["expected_attrs"]
            ):
                raise CheckFailure(f"Correctness assertion mismatch for N={n_val}: {row} vs {expected}")
            samples = [float(x) for x in row["samples_ms"]]
            enriched.append(
                {
                    **expected,
                    "actual_nodes": int(row["actual_nodes"]),
                    "actual_edges": int(row["actual_edges"]),
                    "actual_attrs": int(row["actual_attrs"]),
                    "repetitions": len(samples),
                    "samples_ms": samples,
                    "median_ms": round(statistics.median(samples), 3),
                    "min_ms": min(samples),
                    "max_ms": max(samples),
                }
            )
        return enriched


def verify_learner_stub_unsolved(exercise_dir: Path, config_paths: dict[str, Path]) -> dict[str, Any]:
    stub_path = exercise_dir / config_paths["solution"]
    stub_text = stub_path.read_text(encoding="utf-8")
    if 'Throw "Please implement this class"' not in stub_text:
        raise CheckFailure("Learner stub DotDsl.ps1 was modified and no longer contains the unimplemented throw.")

    try:
        run_pester_in_temp(exercise_dir, config_paths, substitute_example=False)
    except CheckFailure as exc:
        if "8 failed test(s)" not in str(exc):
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
        "Class Node { Node([string]$n) {} Node([string]$n, [hashtable]$a) {} [bool] Equals([object]$o) { return $false } }\n"
        "Class Edge { Edge([string]$f, [string]$t) {} Edge([string]$f, [string]$t, [hashtable]$a) {} [bool] Equals([object]$o) { return $false } }\n"
        "Class Attr { Attr() {} Attr([hashtable]$a) {} [bool] Equals($o) { return $false } }\n"
        "Class Graph { [Node[]]$Nodes = @(); [Edge[]]$Edges = @(); [Attr[]]$Attrs = @(); Graph() {} Graph([object[]]$d) {} }\n"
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
    startup = evidence["startup_timing_ms"]
    compile_t = evidence["compile_timing_ms"]
    rows = evidence["domain_scaling"]

    lines = [
        f"# Verification & Cost Report: {TASK_ID} (`dot-dsl`)",
        "",
        f"- **Generated at (UTC)**: {evidence['timestamp_utc']}",
        f"- **tests.toml present**: `{evidence['tests_toml_present']}` (all {len(evidence['discovered_test_cases'])} cases discovered from `DotDsl.tests.ps1`)",
        f"- **Executed Pester cases**: {pester['PassedCount']}/{pester['TotalCount']} passed (`FailedCount={pester['FailedCount']}`)",
        f"- **Learner stub unsolved**: `{evidence['learner_stub']['unsolved']}` (`sha256={evidence['learner_stub']['stub_sha256']}`)",
        f"- **Working tree unchanged by check**: `{evidence['working_tree_unchanged']}`",
        "",
        "## Tool Versions",
        f"- Python: `{tools['python']}`",
        f"- PowerShell (`pwsh`): `{tools['pwsh']}`",
        f"- Pester: `{tools['pester']}`",
        f"- Git: `{tools['git']}`",
        "",
        "## Process Startup & Compilation (Separated from Algorithm Work)",
        f"- Bare `pwsh` startup ({startup['repetitions']} runs): median `{startup['median_ms']} ms` (range `{startup['min_ms']}..{startup['max_ms']} ms`)",
        f"- Script parse / class compilation `. ./DotDsl.ps1` ({compile_t['repetitions']} runs): median `{compile_t['median_ms']} ms` (range `{compile_t['min_ms']}..{compile_t['max_ms']} ms`)",
        "",
        "## Algorithm Scaling Across 3 Domain Input Sizes",
        "",
        "| N (items) | Nodes / Edges / Attrs | Switch checks | Prior-element copies | Reps | Median (ms) | Range (ms) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['total_items']} | {r['actual_nodes']} / {r['actual_edges']} / {r['actual_attrs']} | "
            f"{r['switch_predicate_checks']} | {r['prior_element_copies']} | {r['repetitions']} | "
            f"{r['median_ms']} | {r['min_ms']}..{r['max_ms']} |"
        )
    lines.extend(["", "## Expected vs Actual Pester Results", ""])
    for t in pester["Tests"]:
        lines.append(f"- `{t['ExpandedName']}`: `{t['Result']}`")
    lines.extend(["", "## Failure-Mode Self-Checks", ""])
    for neg in evidence["negative_self_tests"]:
        lines.append(f"- `{neg['mode']}`: caught=`{neg['caught']}` — {neg['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify dot-dsl reference and scaling cost (R09-T035).")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing results.json/report.md.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / EXERCISE_REL
    work_dir = repo_root / "work" / TASK_ID

    pre_hashes = snapshot_tree_hashes(exercise_dir)
    config_paths = resolve_config_paths(exercise_dir)
    tests_toml_present = (exercise_dir / ".meta" / "tests.toml").is_file()
    discovered_cases = discover_test_cases(exercise_dir / config_paths["test"])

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
    if len(executed_names) != len(discovered_cases):
        raise CheckFailure(f"Expected {len(discovered_cases)} tests, executed {len(executed_names)}.")

    # 2. Verify learner stub remains unsolved.
    learner_stub = verify_learner_stub_unsolved(exercise_dir, config_paths)

    # 3. Measure startup & compile separately, then run correctness-gated 3-size domain benchmark.
    startup_timing = measure_startup_ms(repo_root)
    compile_timing = measure_compile_ms(exercise_dir, config_paths)
    domain_scaling = run_domain_scaling_benchmark(exercise_dir, config_paths)

    # 4. Run negative failure-mode self-checks.
    negative_self_tests = run_negative_self_tests(exercise_dir, config_paths)

    # 5. Assert working tree was not altered.
    post_hashes = snapshot_tree_hashes(exercise_dir)
    working_tree_unchanged = pre_hashes == post_hashes
    if not working_tree_unchanged:
        raise CheckFailure("Working tree under exercises/practice/dot-dsl was modified during check!")

    evidence = {
        "task_id": TASK_ID,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "resolved_config_paths": {k: v.as_posix() for k, v in config_paths.items()},
        "tests_toml_present": tests_toml_present,
        "discovered_test_cases": discovered_cases,
        "named_anchors": list(NAMED_ANCHORS),
        "tool_versions": get_tool_versions(repo_root),
        "reference_pester": reference_pester,
        "learner_stub": learner_stub,
        "startup_timing_ms": startup_timing,
        "compile_timing_ms": compile_timing,
        "domain_scaling": domain_scaling,
        "negative_self_tests": negative_self_tests,
        "working_tree_unchanged": working_tree_unchanged,
    }

    if not args.no_write:
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (work_dir / "report.md").write_text(render_markdown_report(evidence), encoding="utf-8")

    medians = ", ".join(f"N={r['total_items']}:{r['median_ms']}ms" for r in domain_scaling)
    print(
        f"[{TASK_ID}] PASS: executed={reference_pester['TotalCount']} "
        f"passed={reference_pester['PassedCount']} failed={reference_pester['FailedCount']} | "
        f"stub_unsolved={learner_stub['unsolved']} | medians=[{medians}] | "
        f"negative_checks={len(negative_self_tests)}/3"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckFailure as err:
        print(f"[{TASK_ID}] FAIL: {err}", file=sys.stderr)
        sys.exit(1)
