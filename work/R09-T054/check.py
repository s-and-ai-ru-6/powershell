#!/usr/bin/env python3
"""Readability refactor verification harness for exercises/practice/micro-blog (R09-T054)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_REL = pathlib.Path("exercises/practice/micro-blog")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = REPO_ROOT / "work" / "R09-T054" / "results.json"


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


def run_pester_with_source(
    exercise_dir: pathlib.Path,
    solution_rel: pathlib.Path,
    test_rel: pathlib.Path,
    mode: str,
    override_code: str | None = None,
) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r09_t054_{mode}_") as tmp_root:
        work_ex = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, work_ex)

        sol_path = work_ex / solution_rel
        tst_path = work_ex / test_rel

        if override_code is not None:
            sol_path.write_text(override_code, encoding="utf-8")
        if mode == "zero-test":
            tst_path.unlink()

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


def compare_before_after_outputs(before_code: str, after_code: str) -> list[dict]:
    """Compare before/after reference outputs on all 16 suite posts plus empty-string boundary."""
    posts = [
        ("empty string boundary", ""),
        ("English language short", "Hi"),
        ("English language long", "Hello there"),
        ("German language short (broth)", "brühe"),
        ("German language long (bear carpet -> beards)", "Bärteppich"),
        ("Bulgarian language short (good)", "Добър"),
        ("Greek language short (health)", "υγειά"),
        ("Maths short", "a=πr²"),
        ("Maths long", "∅⊊ℕ⊊ℤ⊊ℚ⊊ℝ⊊ℂ"),
        ("English and emoji short", "Fly 🛫"),
        ("Emoji short", "💇"),
        ("Emoji long", "❄🌡🤧🤒🏥🕰😀"),
        ("Royal Flush?", "🃎🂸🃅🃋🃍🃁🃊"),
        ("Chess pieces", "♜♞♝♛♚♟︎"),
        ("Zodiac signs", "♈︎♉︎♊︎♋︎♌︎♍︎♎︎♏︎♐︎♑︎♒︎♓︎"),
        ("Music notes", "𝄠♭𝅘𝅥𝆕♫♬𝅘𝅥𝅯♯"),
        ("Egyptian Hieroglyphs", "𓂀𓅁𓅊𓁁☥𓁏"),
    ]
    with tempfile.TemporaryDirectory(prefix="r09_t054_cmp_") as tmp_root:
        tmp_dir = pathlib.Path(tmp_root)
        before_ps1 = tmp_dir / "MicroBlog.before.ps1"
        after_ps1 = tmp_dir / "MicroBlog.after.ps1"
        cases_json = tmp_dir / "cases.json"
        before_ps1.write_text(before_code, encoding="utf-8")
        after_ps1.write_text(after_code, encoding="utf-8")
        cases_json.write_text(
            json.dumps([{"name": name, "post": post} for name, post in posts], ensure_ascii=False),
            encoding="utf-8",
        )

        ps_cmd = f"""
$cases = Get-Content -Raw -Encoding UTF8 '{cases_json}' | ConvertFrom-Json
$results = foreach ($c in $cases) {{
    . '{before_ps1}'
    $beforeOut = Invoke-MicroBlog -Post $c.post
    . '{after_ps1}'
    $afterOut = Invoke-MicroBlog -Post $c.post
    [PSCustomObject]@{{
        name = $c.name
        input = $c.post
        before = $beforeOut
        after = $afterOut
        match = ($beforeOut -ceq $afterOut)
    }}
}}
Write-Output ('__CMP_JSON__' + ($results | ConvertTo-Json -Compress))
"""
        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=True)
        for line in proc.stdout.splitlines():
            if line.startswith("__CMP_JSON__"):
                return json.loads(line[len("__CMP_JSON__") :])
        raise RuntimeError("Missing __CMP_JSON__ output")


def main() -> int:
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    solution_rel, test_rel, example_rel = load_exercise_paths(EXERCISE_DIR)
    sol_file = EXERCISE_DIR / solution_rel
    tst_file = EXERCISE_DIR / test_rel
    exp_file = EXERCISE_DIR / example_rel

    sol_before = sha256_file(sol_file)
    tst_before = sha256_file(tst_file)
    stub_unsolved = 'Throw "Please implement this function"' in sol_file.read_text(encoding="utf-8")

    before_code = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"main:{EXERCISE_REL / example_rel}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    after_code = exp_file.read_text(encoding="utf-8")

    before_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "before-reference", before_code)
    after_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "after-reference", after_code)
    broken_code = "Function Invoke-MicroBlog { Param([string]$Post) return 'WRONG' }\n"
    broken_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "broken-ref", broken_code)
    zero_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "zero-test", after_code)
    nonzero_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "nonzero-exit", after_code)
    stub_run = run_pester_with_source(EXERCISE_DIR, solution_rel, test_rel, "stub")
    comparisons = compare_before_after_outputs(before_code, after_code)

    sol_after = sha256_file(sol_file)
    tst_after = sha256_file(tst_file)
    hashes_unchanged = (sol_before == sol_after) and (tst_before == tst_after)

    anchors_present = (
        "English language short" in after_run["passed_names"]
        and "English language long" in after_run["passed_names"]
    )
    all_outputs_match = all(item["match"] is True for item in comparisons)

    all_ok = (
        stub_unsolved
        and hashes_unchanged
        and before_run["check_exit_code"] == 0
        and after_run["check_exit_code"] == 0
        and before_run["total_count"] == 16
        and after_run["total_count"] == 16
        and after_run["failed_count"] == 0
        and anchors_present
        and all_outputs_match
        and broken_run["check_exit_code"] != 0
        and zero_run["check_exit_code"] != 0
        and nonzero_run["check_exit_code"] != 0
        and stub_run["check_exit_code"] != 0
    )

    evidence = {
        "task_id": "R09-T054",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "MicroBlog.ps1": {"before": sol_before, "after": sol_after},
            "MicroBlog.tests.ps1": {"before": tst_before, "after": tst_after},
            "unchanged": hashes_unchanged,
        },
        "stub_unsolved": stub_unsolved,
        "anchors": ["MicroBlog test cases", "English language short", "English language long"],
        "anchors_present": anchors_present,
        "all_before_after_outputs_match": all_outputs_match,
        "expected": {
            "total_count": 16,
            "failed_count": 0,
            "all_before_after_outputs_match": True,
            "failure_modes_rejected": True,
        },
        "actual": {
            "before_reference": before_run,
            "after_reference": after_run,
            "before_after_comparisons": comparisons,
            "failure_modes": {
                "broken_reference": broken_run,
                "zero_test": zero_run,
                "nonzero_exit": nonzero_run,
                "learner_stub": stub_run,
            },
        },
        "exit_code": 0 if all_ok else 1,
    }

    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2, ensure_ascii=False))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
