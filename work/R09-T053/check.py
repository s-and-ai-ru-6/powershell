#!/usr/bin/env python3
"""Mutation-driven regression check for exercises/practice/transpose (R09-T053)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_REL = pathlib.Path("exercises/practice/transpose")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = REPO_ROOT / "work" / "R09-T053" / "results.json"

MUTANT_TARGET = "for ($row = 0; $row -lt $rows; $row++) {"
MUTANT_REPLACEMENT = "for ($row = 0; $row -lt ($rows - 1); $row++) {"


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_exercise_paths(exercise_dir: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    config = json.loads((exercise_dir / ".meta" / "config.json").read_text(encoding="utf-8"))
    files = config["files"]
    return (
        pathlib.Path(files["solution"][0]),
        pathlib.Path(files["test"][0]),
        pathlib.Path(files["example"][0]),
    )


def get_tool_versions() -> dict:
    pwsh_ver = subprocess.run(["pwsh", "--version"], capture_output=True, text=True, check=False).stdout.strip()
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
    return {"python3": sys.version.split()[0], "pwsh": pwsh_ver, "pester": pester_ver}


def run_pester_in_copy(
    exercise_dir: pathlib.Path,
    solution_rel: pathlib.Path,
    test_rel: pathlib.Path,
    example_rel: pathlib.Path,
    mode: str,
) -> dict:
    """Copy exercise including dotfiles into a temp dir, substitute solution, and run Invoke-Pester -PassThru."""
    with tempfile.TemporaryDirectory(prefix=f"r09_t053_{mode}_") as tmp_root:
        work_ex = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, work_ex)

        sol_path = work_ex / solution_rel
        tst_path = work_ex / test_rel
        exp_path = work_ex / example_rel

        if mode == "reference":
            shutil.copy2(exp_path, sol_path)
        elif mode == "mutant":
            src = exp_path.read_text(encoding="utf-8")
            if MUTANT_TARGET not in src:
                raise RuntimeError("Expected mutant target line was not found in Transpose.example.ps1")
            sol_path.write_text(src.replace(MUTANT_TARGET, MUTANT_REPLACEMENT, 1), encoding="utf-8")
        elif mode == "zero-test":
            shutil.copy2(exp_path, sol_path)
            tst_path.unlink()
        elif mode == "stub":
            pass
        elif mode == "nonzero-exit":
            shutil.copy2(exp_path, sol_path)
        else:
            raise ValueError(f"Unknown mode: {mode}")

        ps_cmd = (
            "Import-Module Pester; "
            "$result = Invoke-Pester -Path '.' -PassThru; "
            "$failedNames = @($result.Failed | ForEach-Object { $_.ExpandedName }); "
            "$passedNames = @($result.Passed | ForEach-Object { $_.ExpandedName }); "
            "Write-Output ('__PESTER_JSON__' + (@{"
            "pwshVersion=$PSVersionTable.PSVersion.ToString();"
            "pesterVersion=(Get-Module Pester).Version.ToString();"
            "totalCount=($result ? $result.TotalCount : 0);"
            "passedCount=($result ? $result.PassedCount : 0);"
            "failedCount=($result ? $result.FailedCount : 0);"
            "passedNames=$passedNames;"
            "failedNames=$failedNames"
            "} | ConvertTo-Json -Compress))"
        )
        if mode == "nonzero-exit":
            ps_cmd += "; exit 1"

        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], cwd=work_ex, capture_output=True, text=True)
        payload = {}
        for line in proc.stdout.splitlines():
            if line.startswith("__PESTER_JSON__"):
                payload = json.loads(line[len("__PESTER_JSON__") :])
                break

        total_count = int(payload.get("totalCount") or 0)
        passed_count = int(payload.get("passedCount") or 0)
        failed_count = int(payload.get("failedCount") or 0)
        check_exit = 0 if (proc.returncode == 0 and total_count > 0 and failed_count == 0) else 1

        return {
            "mode": mode,
            "child_returncode": proc.returncode,
            "check_exit_code": check_exit,
            "total_count": total_count,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "passed_names": payload.get("passedNames", []),
            "failed_names": payload.get("failedNames", []),
        }


def run_direct_comparison(
    exercise_dir: pathlib.Path,
    example_rel: pathlib.Path,
) -> list[dict]:
    """Run original and mutated reference against minimal inputs in isolated temp copies."""
    inputs = [
        {"name": "empty string", "text": "", "expected": ""},
        {"name": "smallest single-char input", "text": "A", "expected": "A"},
        {"name": "two characters in a row", "text": "A1", "expected": "A\n1"},
    ]
    with tempfile.TemporaryDirectory(prefix="r09_t053_direct_") as tmp_root:
        tmp_dir = pathlib.Path(tmp_root)
        orig_file = tmp_dir / "Transpose.orig.ps1"
        mut_file = tmp_dir / "Transpose.mutant.ps1"
        src = (exercise_dir / example_rel).read_text(encoding="utf-8")
        orig_file.write_text(src, encoding="utf-8")
        mut_file.write_text(src.replace(MUTANT_TARGET, MUTANT_REPLACEMENT, 1), encoding="utf-8")

        ps_cases = json.dumps(inputs)
        ps_cmd = f"""
$cases = '{ps_cases}' | ConvertFrom-Json
$out = foreach ($c in $cases) {{
    . '{orig_file}'
    $origVal = Invoke-Transpose -Text $c.text
    . '{mut_file}'
    $mutVal = Invoke-Transpose -Text $c.text
    [PSCustomObject]@{{
        name = $c.name
        input = $c.text
        expected = $c.expected
        original = $origVal
        mutant = $mutVal
    }}
}}
Write-Output ('__DIRECT_JSON__' + ($out | ConvertTo-Json -Compress))
"""
        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=True)
        for line in proc.stdout.splitlines():
            if line.startswith("__DIRECT_JSON__"):
                return json.loads(line[len("__DIRECT_JSON__") :])
        raise RuntimeError("Missing __DIRECT_JSON__ output from direct comparison")


def main() -> int:
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    solution_rel, test_rel, example_rel = load_exercise_paths(EXERCISE_DIR)
    sol_file = EXERCISE_DIR / solution_rel
    tst_file = EXERCISE_DIR / test_rel

    sol_before = sha256_file(sol_file)
    tst_before = sha256_file(tst_file)
    stub_unsolved = 'Throw "Please implement this function"' in sol_file.read_text(encoding="utf-8")

    ref_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "reference")
    mut_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "mutant")
    zero_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "zero-test")
    nonzero_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "nonzero-exit")
    stub_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "stub")
    direct_cases = run_direct_comparison(EXERCISE_DIR, example_rel)

    sol_after = sha256_file(sol_file)
    tst_after = sha256_file(tst_file)
    hashes_unchanged = (sol_before == sol_after) and (tst_before == tst_after)

    rejecting_case = "two characters in a row"
    empty_case = "empty string"
    mutant_rejected_named = (
        rejecting_case in mut_run["failed_names"]
        and empty_case in mut_run["passed_names"]
        and mut_run["check_exit_code"] != 0
    )
    direct_ok = (
        len(direct_cases) == 3
        and direct_cases[0]["original"] == ""
        and direct_cases[1]["original"] == "A"
        and direct_cases[1]["mutant"] == ""
        and direct_cases[2]["original"] == "A\n1"
        and direct_cases[2]["mutant"] == "A"
    )

    all_ok = (
        stub_unsolved
        and hashes_unchanged
        and ref_run["check_exit_code"] == 0
        and ref_run["total_count"] == 13
        and ref_run["failed_count"] == 0
        and empty_case in ref_run["passed_names"]
        and rejecting_case in ref_run["passed_names"]
        and mutant_rejected_named
        and zero_run["check_exit_code"] != 0
        and nonzero_run["check_exit_code"] != 0
        and stub_run["check_exit_code"] != 0
        and direct_ok
    )

    evidence = {
        "task_id": "R09-T053",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "mutant_diff": {
            "file": str(EXERCISE_REL / example_rel),
            "original": MUTANT_TARGET,
            "mutated": MUTANT_REPLACEMENT,
            "rejecting_test_uuid": "a89ce8a3-c940-4703-a688-3ea39412fbcb",
            "rejecting_test_name": rejecting_case,
        },
        "learner_hashes": {
            "Transpose.ps1": {"before": sol_before, "after": sol_after},
            "Transpose.tests.ps1": {"before": tst_before, "after": tst_after},
            "unchanged": hashes_unchanged,
        },
        "stub_unsolved": stub_unsolved,
        "expected": {
            "reference_exit_code": 0,
            "reference_total_count": 13,
            "reference_failed_count": 0,
            "mutant_rejected_by_two_characters_in_a_row": True,
            "zero_test_rejected": True,
            "nonzero_child_exit_rejected": True,
            "stub_rejected": True,
            "direct_comparison_ok": True,
        },
        "actual": {
            "reference": ref_run,
            "mutant": mut_run,
            "zero_test": zero_run,
            "nonzero_exit": nonzero_run,
            "learner_stub": stub_run,
            "direct_comparison": direct_cases,
            "mutant_rejected_by_two_characters_in_a_row": mutant_rejected_named,
            "direct_comparison_ok": direct_ok,
        },
        "exit_code": 0 if all_ok else 1,
    }

    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
