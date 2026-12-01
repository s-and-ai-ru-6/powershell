#!/usr/bin/env python3
"""Complexity and scaling verification harness for exercises/practice/pig-latin (R09-T055)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXERCISE_REL = pathlib.Path("exercises/practice/pig-latin")
EXERCISE_DIR = REPO_ROOT / EXERCISE_REL
EVIDENCE_PATH = REPO_ROOT / "work" / "R09-T055" / "results.json"

BASE_WORD_PAIRS = [
    ("apple", "appleay"),
    ("pig", "igpay"),
    ("square", "aresquay"),
    ("rhythm", "ythmrhay"),
    ("yellow", "ellowyay"),
    ("xray", "xrayay"),
    ("yttria", "yttriaay"),
    ("quick", "ickquay"),
    ("fast", "astfay"),
    ("run", "unray"),
]
INPUT_WORD_SIZES = [50, 250, 1000]
REPETITIONS = 7
STARTUP_REPS = 5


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
    with tempfile.TemporaryDirectory(prefix=f"r09_t055_{mode}_") as tmp_root:
        work_ex = pathlib.Path(tmp_root) / exercise_dir.name
        shutil.copytree(exercise_dir, work_ex)

        sol_path = work_ex / solution_rel
        tst_path = work_ex / test_rel
        exp_path = work_ex / example_rel

        if mode == "reference":
            shutil.copy2(exp_path, sol_path)
        elif mode == "broken-ref":
            sol_path.write_text(
                "Function Invoke-PigLatin { Param([string]$Text) return 'brokenay' }\n",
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


def measure_pwsh_startup(reps: int) -> dict:
    samples_ms = []
    for _ in range(reps):
        t0 = time.perf_counter()
        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", "exit 0"], capture_output=True, text=True)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            raise RuntimeError("pwsh startup probe failed")
        samples_ms.append(round(elapsed_ms, 3))
    return {
        "repetitions": reps,
        "samples_ms": samples_ms,
        "median_ms": round(statistics.median(samples_ms), 3),
    }


def build_phrase_and_expected(word_count: int) -> tuple[str, str]:
    cycles = word_count // len(BASE_WORD_PAIRS)
    rem = word_count % len(BASE_WORD_PAIRS)
    pairs = BASE_WORD_PAIRS * cycles + BASE_WORD_PAIRS[:rem]
    return " ".join(w for w, _ in pairs), " ".join(e for _, e in pairs)


def measure_scaling(exercise_dir: pathlib.Path, example_rel: pathlib.Path) -> dict:
    """Assert correctness on all 3 domain input sizes first, then measure warm in-process timings."""
    cases = []
    for w_count in INPUT_WORD_SIZES:
        phrase, expected = build_phrase_and_expected(w_count)
        cases.append(
            {
                "word_count": w_count,
                "char_length": len(phrase),
                "phrase": phrase,
                "expected": expected,
            }
        )

    with tempfile.TemporaryDirectory(prefix="r09_t055_bench_") as tmp_root:
        tmp_dir = pathlib.Path(tmp_root)
        ref_ps1 = tmp_dir / "PigLatin.example.ps1"
        cases_json = tmp_dir / "cases.json"
        shutil.copy2(exercise_dir / example_rel, ref_ps1)
        cases_json.write_text(json.dumps(cases), encoding="utf-8")

        ps_cmd = f"""
. '{ref_ps1}'
$cases = Get-Content -Raw -Encoding UTF8 '{cases_json}' | ConvertFrom-Json

# 1. Assert correctness on all benchmark inputs BEFORE timing (plus 1 warmup invocation).
foreach ($c in $cases) {{
    $got = Invoke-PigLatin -Text $c.phrase
    if ($got -cne $c.expected) {{
        throw "Correctness check failed for word_count=$($c.word_count)"
    }}
}}

# 2. Measure warm in-process execution time across {REPETITIONS} repetitions per size.
$bench = foreach ($c in $cases) {{
    $samples = for ($r = 0; $r -lt {REPETITIONS}; $r++) {{
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $null = Invoke-PigLatin -Text $c.phrase
        $sw.Stop()
        [Math]::Round($sw.Elapsed.TotalMilliseconds, 4)
    }}
    [PSCustomObject]@{{
        word_count = $c.word_count
        char_length = $c.char_length
        correctness_verified = $true
        samples_ms = $samples
    }}
}}
Write-Output ('__BENCH_JSON__' + ($bench | ConvertTo-Json -Compress))
"""
        proc = subprocess.run(["pwsh", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=True)
        raw_bench = None
        for line in proc.stdout.splitlines():
            if line.startswith("__BENCH_JSON__"):
                raw_bench = json.loads(line[len("__BENCH_JSON__") :])
                break
        if raw_bench is None:
            raise RuntimeError("Missing __BENCH_JSON__ output")

    summary = []
    for entry in raw_bench:
        samples = [float(x) for x in entry["samples_ms"]]
        med = round(statistics.median(samples), 4)
        summary.append(
            {
                "word_count": int(entry["word_count"]),
                "char_length": int(entry["char_length"]),
                "correctness_verified": bool(entry["correctness_verified"]),
                "repetitions": len(samples),
                "samples_ms": samples,
                "min_ms": round(min(samples), 4),
                "median_ms": med,
                "max_ms": round(max(samples), 4),
                "median_us_per_word": round((med * 1000.0) / int(entry["word_count"]), 3),
            }
        )

    return {
        "cold_pwsh_startup": measure_pwsh_startup(STARTUP_REPS),
        "in_process_measurements": summary,
    }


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
    scaling = measure_scaling(EXERCISE_DIR, example_rel)

    sol_after = sha256_file(sol_file)
    tst_after = sha256_file(tst_file)
    hashes_unchanged = (sol_before == sol_after) and (tst_before == tst_after)

    named_cases_present = (
        "word beginning with a" in ref_run["passed_names"]
        and "word beginning with p" in ref_run["passed_names"]
        and "a whole phrase" in ref_run["passed_names"]
    )
    measurements = scaling["in_process_measurements"]
    scaling_ok = (
        len(measurements) == 3
        and all(m["correctness_verified"] and m["repetitions"] >= 5 for m in measurements)
    )

    all_ok = (
        stub_unsolved
        and hashes_unchanged
        and ref_run["check_exit_code"] == 0
        and ref_run["total_count"] == 23
        and ref_run["failed_count"] == 0
        and named_cases_present
        and broken_run["check_exit_code"] != 0
        and zero_run["check_exit_code"] != 0
        and nonzero_run["check_exit_code"] != 0
        and stub_run["check_exit_code"] != 0
        and scaling_ok
    )

    evidence = {
        "task_id": "R09-T055",
        "exercise": str(EXERCISE_REL),
        "tool_versions": get_tool_versions(),
        "learner_hashes": {
            "PigLatin.ps1": {"before": sol_before, "after": sol_after},
            "PigLatin.tests.ps1": {"before": tst_before, "after": tst_after},
            "unchanged": hashes_unchanged,
        },
        "stub_unsolved": stub_unsolved,
        "expected": {
            "pester_total_count": 23,
            "pester_failed_count": 0,
            "named_cases_present": True,
            "scaling_sizes_count": 3,
            "min_repetitions_per_size": 5,
            "failure_modes_rejected": True,
        },
        "actual": {
            "reference": ref_run,
            "named_cases_present": named_cases_present,
            "scaling": scaling,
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
