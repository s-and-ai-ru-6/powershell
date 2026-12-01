#!/usr/bin/env python3
"""Contract examples verification harness for exercises/practice/knapsack (R09-T050)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_REL = pathlib.Path("exercises/practice/knapsack")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = REPO_ROOT / "work" / "R09-T050" / "results.json"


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
    with tempfile.TemporaryDirectory(prefix=f"r09_t050_{mode}_") as tmp_root:
        work_ex = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, work_ex)

        sol_path = work_ex / solution_rel
        tst_path = work_ex / test_rel
        exp_path = work_ex / example_rel

        if mode == "reference":
            shutil.copy2(exp_path, sol_path)
        elif mode == "broken-ref":
            sol_path.write_text(
                "Function Get-MaximumValue { Param([int]$MaxWeight, [object[]]$Items) return -1 }\n",
                encoding="utf-8",
            )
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
            "$passedNames = @($result.Passed | ForEach-Object { $_.ExpandedName }); "
            "$failedNames = @($result.Failed | ForEach-Object { $_.ExpandedName }); "
            "Write-Output ('__PESTER_JSON__' + (@{"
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


def reproduce_contract_cases(exercise_dir: pathlib.Path, example_rel: pathlib.Path) -> list[dict]:
    """Reproduce the selected contract cases directly against a temporary copy of Knapsack.example.ps1."""
    with tempfile.TemporaryDirectory(prefix="r09_t050_cases_") as tmp_root:
        ref_copy = pathlib.Path(tmp_root) / "Knapsack.example.ps1"
        shutil.copy2(exercise_dir / example_rel, ref_copy)

        ps_cmd = f"""
. '{ref_copy}'
$case1 = Get-MaximumValue -MaxWeight 100 -Items @()
$case2 = Get-MaximumValue -MaxWeight 10 -Items @([PSCustomObject]@{{Weight = 100; Value = 1}})
$case3 = Get-MaximumValue -MaxWeight 10 -Items @(
    [PSCustomObject]@{{Weight = 5; Value = 10}}
    [PSCustomObject]@{{Weight = 4; Value = 40}}
    [PSCustomObject]@{{Weight = 6; Value = 30}}
    [PSCustomObject]@{{Weight = 4; Value = 50}}
)
$out = @(
    [PSCustomObject]@{{ case = 'no items'; max_weight = 100; item_count = 0; expected = 0; actual = $case1; type = $case1.GetType().Name }}
    [PSCustomObject]@{{ case = 'one item, too heavy'; max_weight = 10; item_count = 1; expected = 0; actual = $case2; type = $case2.GetType().Name }}
    [PSCustomObject]@{{ case = 'example knapsack'; max_weight = 10; item_count = 4; expected = 90; actual = $case3; type = $case3.GetType().Name }}
)
Write-Output ('__CASES_JSON__' + ($out | ConvertTo-Json -Compress))
"""
        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=True)
        for line in proc.stdout.splitlines():
            if line.startswith("__CASES_JSON__"):
                return json.loads(line[len("__CASES_JSON__") :])
        raise RuntimeError("Missing __CASES_JSON__ output")


def main() -> int:
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    solution_rel, test_rel, example_rel = load_exercise_paths(EXERCISE_DIR)
    sol_file = EXERCISE_DIR / solution_rel
    tst_file = EXERCISE_DIR / test_rel

    sol_before = sha256_file(sol_file)
    tst_before = sha256_file(tst_file)
    stub_unsolved = 'Throw "Please implement this function"' in sol_file.read_text(encoding="utf-8")

    ref_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "reference")
    broken_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "broken-ref")
    zero_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "zero-test")
    nonzero_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "nonzero-exit")
    stub_run = run_pester_in_copy(EXERCISE_DIR, solution_rel, test_rel, example_rel, "stub")
    contract_cases = reproduce_contract_cases(EXERCISE_DIR, example_rel)

    sol_after = sha256_file(sol_file)
    tst_after = sha256_file(tst_file)
    hashes_unchanged = (sol_before == sol_after) and (tst_before == tst_after)

    named_cases_present = (
        "no items" in ref_run["passed_names"]
        and "one item, too heavy" in ref_run["passed_names"]
    )
    decision_table_ok = len(contract_cases) == 3 and all(
        c["expected"] == c["actual"] and c["type"] == "Int32" for c in contract_cases
    )

    all_ok = (
        stub_unsolved
        and hashes_unchanged
        and ref_run["check_exit_code"] == 0
        and ref_run["total_count"] == 7
        and ref_run["failed_count"] == 0
        and named_cases_present
        and decision_table_ok
        and broken_run["check_exit_code"] != 0
        and zero_run["check_exit_code"] != 0
        and nonzero_run["check_exit_code"] != 0
        and stub_run["check_exit_code"] != 0
    )

    evidence = {
        "task_id": "R09-T050",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "Knapsack.ps1": {"before": sol_before, "after": sol_after},
            "Knapsack.tests.ps1": {"before": tst_before, "after": tst_after},
            "unchanged": hashes_unchanged,
        },
        "stub_unsolved": stub_unsolved,
        "anchors": ["Knapsack test cases", "no items", "one item, too heavy"],
        "named_cases_present": named_cases_present,
        "decision_table_ok": decision_table_ok,
        "expected": {
            "pester_total_count": 7,
            "pester_failed_count": 0,
            "decision_table_ok": True,
            "failure_modes_rejected": True,
        },
        "actual": {
            "reference": ref_run,
            "contract_cases": contract_cases,
            "failure_modes": {
                "broken_reference": broken_run,
                "zero_test": zero_run,
                "nonzero_exit": nonzero_run,
                "learner_stub": stub_run,
            },
        },
        "exit_code": 0 if all_ok else 1,
    }

    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
