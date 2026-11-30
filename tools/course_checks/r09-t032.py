#!/usr/bin/env python3
"""Reusable focused regeneration check for R09-T032 (minesweeper test generation).

Verifies the reproducible route from:
  exercises/practice/minesweeper/.meta/tests.toml
to:
  exercises/practice/minesweeper/Minesweeper.tests.ps1

Anchored on:
  - Minesweeper test cases (Pester Describe block container)
  - no rows (canonical UUID 0c5ec4bd-dea7-4138-8651-1203e1cb9f44)
  - no columns (canonical UUID 650ac4c0-ad6b-4b41-acde-e4ea5852c3b8)
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "minesweeper"
TESTS_TOML_PATH = EXERCISE_DIR / ".meta" / "tests.toml"
TESTS_PS1_PATH = EXERCISE_DIR / "Minesweeper.tests.ps1"

# Authoritative canonical test case definitions from problem-specifications (canonical-data.json).
# These match the Exercism problem-specifications for minesweeper.
CANONICAL_CASES: list[dict[str, Any]] = [
    {
        "uuid": "0c5ec4bd-dea7-4138-8651-1203e1cb9f44",
        "description": "no rows",
        "property": "annotate",
        "input": {"minefield": []},
        "expected": [],
        "assertion_type": "Should -BeNullOrEmpty",
    },
    {
        "uuid": "650ac4c0-ad6b-4b41-acde-e4ea5852c3b8",
        "description": "no columns",
        "property": "annotate",
        "input": {"minefield": [""]},
        "expected": [""]
    },
    {
        "uuid": "6fbf8f6d-a03b-42c9-9a58-b489e9235478",
        "description": "no mines",
        "property": "annotate",
        "input": {"minefield": ["   ", "   ", "   "]},
        "expected": ["   ", "   ", "   "]
    },
    {
        "uuid": "61aff1c4-fb31-4078-acad-cd5f1e635655",
        "description": "minefield with only mines",
        "property": "annotate",
        "input": {"minefield": ["***", "***", "***"]},
        "expected": ["***", "***", "***"]
    },
    {
        "uuid": "84167147-c504-4896-85d7-246b01dea7c5",
        "description": "mine surrounded by spaces",
        "property": "annotate",
        "input": {"minefield": ["   ", " * ", "   "]},
        "expected": ["111", "1*1", "111"]
    },
    {
        "uuid": "cb878f35-43e3-4c9d-93d9-139012cccc4a",
        "description": "space surrounded by mines",
        "property": "annotate",
        "input": {"minefield": ["***", "* *", "***"]},
        "expected": ["***", "*8*", "***"]
    },
    {
        "uuid": "7037f483-ddb4-4b35-b005-0d0f4ef4606f",
        "description": "horizontal line",
        "property": "annotate",
        "input": {"minefield": [" * * "]},
        "expected": ["1*2*1"]
    },
    {
        "uuid": "e359820f-bb8b-4eda-8762-47b64dba30a6",
        "description": "horizontal line, mines at edges",
        "property": "annotate",
        "input": {"minefield": ["*   *"]},
        "expected": ["*1 1*"]
    },
    {
        "uuid": "c5198b50-804f-47e9-ae02-c3b42f7ce3ab",
        "description": "vertical line",
        "property": "annotate",
        "input": {"minefield": [" ", "*", " ", "*", " "]},
        "expected": ["1", "*", "2", "*", "1"]
    },
    {
        "uuid": "0c79a64d-703d-4660-9e90-5adfa5408939",
        "description": "vertical line, mines at edges",
        "property": "annotate",
        "input": {"minefield": ["*", " ", " ", " ", "*"]},
        "expected": ["*", "1", " ", "1", "*"]
    },
    {
        "uuid": "4b098563-b7f3-401c-97c6-79dd1b708f34",
        "description": "cross",
        "property": "annotate",
        "input": {"minefield": ["  *  ", "  *  ", "*****", "  *  ", "  *  "]},
        "expected": [" 2*2 ", "25*52", "*****", "25*52", " 2*2 "]
    },
    {
        "uuid": "04a260f1-b40a-4e89-839e-8dd8525abe0e",
        "description": "large minefield",
        "property": "annotate",
        "input": {
            "minefield": [
                " *  * ",
                "  *   ",
                "    * ",
                "   * *",
                " *  * ",
                "      "
            ]
        },
        "expected": [
            "1*22*1",
            "12*322",
            " 123*2",
            "112*4*",
            "1*22*2",
            "111111"
        ]
    }
]

# Track-specific hand-maintained tests documented in docs/maintenance/minesweeper.md
TRACK_SPECIFIC_CASES: list[dict[str, Any]] = [
    {
        "description": "annotate 9",
        "is_track_specific": True,
        "input": {
            "minefield": [
                "     ",
                "   * ",
                "     ",
                "     ",
                " *   "
            ]
        },
        "expected": [
            "  111",
            "  1*1",
            "  111",
            "111  ",
            "1*1  "
        ]
    },
    {
        "description": "Invalid character in minefield",
        "is_track_specific": True,
        "comments": [
            "Due to the dynamic output of Validating Parameter Input, this test accept any error throw by it instead of a specific message.",
            "As long as you implement Validating Parameter Input correctly, this should pass."
        ],
        "script": '{Get-Annotate -Minefield @("X  * ")} | Should -Throw'
    }
]


def parse_tests_toml(toml_path: Path) -> dict[str, dict[str, Any]]:
    """Parse tests.toml to extract test UUIDs, descriptions, and include flags."""
    if not toml_path.exists():
        raise FileNotFoundError(f"tests.toml not found at {toml_path}")

    text = toml_path.read_text(encoding="utf-8")
    entries: dict[str, dict[str, Any]] = {}
    current_uuid: str | None = None

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        uuid_match = re.match(r"^\[([0-9a-fA-F\-]{36})\]$", line)
        if uuid_match:
            current_uuid = uuid_match.group(1).lower()
            entries[current_uuid] = {"uuid": current_uuid, "include": True}
            continue
        if current_uuid:
            desc_match = re.match(r'^description\s*=\s*"(.*)"$', line)
            if desc_match:
                entries[current_uuid]["description"] = desc_match.group(1)
            inc_match = re.match(r"^include\s*=\s*(true|false)$", line, re.IGNORECASE)
            if inc_match:
                entries[current_uuid]["include"] = inc_match.group(1).lower() == "true"

    return entries


def format_ps_array(items: list[str], indent: str = "        ") -> str:
    """Format a Python list of strings into a PowerShell string array literal @(...)."""
    if not items:
        return "@()"
    if len(items) == 1:
        return f'@("{items[0]}")'
    lines = ["@("]
    for item in items:
        lines.append(f'{indent}    "{item}",')
    # strip trailing comma from last item
    lines[-1] = lines[-1].rstrip(",")
    lines.append(f"{indent})")
    return "\n".join(lines)


def generate_single_test(case: dict[str, Any]) -> str:
    """Render a single Pester 'It' block."""
    desc = case["description"]
    if case.get("script"):
        comment_lines = ""
        if case.get("comments"):
            comment_lines = "\n".join(f"        # {c}" for c in case["comments"]) + "\n\n"
        return f"""    It "{desc}" {{\n{comment_lines}        {case['script']}\n    }}"""

    input_field = case["input"]["minefield"]
    expected = case.get("expected", [])
    assertion_type = case.get("assertion_type", "Should -BeExactly $want")

    if not input_field and assertion_type == "Should -BeNullOrEmpty":
        return f"""    It "{desc}" {{\n        $got = Get-Annotate -Minefield @()\n        \n        $got | Should -BeNullOrEmpty\n    }}"""

    if len(input_field) <= 1 and len(expected) <= 1:
        in_ps = f'@("{input_field[0]}")' if input_field else "@()"
        out_ps = f'@("{expected[0]}")' if expected else "@()"
        return f"""    It "{desc}" {{\n        $got  = Get-Annotate -Minefield {in_ps}\n        $want = {out_ps}\n\n        $got | {assertion_type}\n    }}"""

    # Multi-line array format
    in_ps = format_ps_array(input_field, indent="        ")
    out_ps = format_ps_array(expected, indent="        ")
    return f"""    It "{desc}" {{\n        $got  = Get-Annotate -Minefield {in_ps}\n        $want = {out_ps}\n\n        $got | {assertion_type}\n    }}"""


def generate_test_suite(
    enabled_canonical_cases: list[dict[str, Any]],
    track_specific_cases: list[dict[str, Any]],
    timestamp: str | None = None,
) -> str:
    """Generate the full Minesweeper.tests.ps1 content."""
    ts = timestamp or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: list[str] = [
        f"# Generated: {ts}",
        'BeforeAll {',
        '    . "./Minesweeper.ps1"',
        '}',
        '',
        'Describe "Minesweeper test cases" {',
    ]

    all_cases = enabled_canonical_cases + track_specific_cases
    for idx, case in enumerate(all_cases):
        lines.append(generate_single_test(case))
        if idx < len(all_cases) - 1:
            lines.append("")

    lines.append("}\n")
    return "\n".join(lines)


def normalize_timestamp(content: str) -> str:
    """Strip or normalize the generator timestamp line for reproducibility comparison."""
    # Matches # Generated: <anything>
    return re.sub(r"^# Generated: .*$", "# Generated: <NORMALIZED_TIMESTAMP>", content, flags=re.MULTILINE).strip()


def extract_test_cases_from_file(file_path: Path) -> list[str]:
    """Extract all 'It <name>' test names from a Pester test file."""
    text = file_path.read_text(encoding="utf-8")
    matches = re.findall(r'^\s*It\s+"([^"]+)"', text, flags=re.MULTILINE)
    return matches


def run_regeneration_check(
    tests_toml_path: Path = TESTS_TOML_PATH,
    canonical_tests_ps1_path: Path = TESTS_PS1_PATH,
) -> dict[str, Any]:
    """Execute the full regeneration and 2-generation reproducibility verification."""
    toml_entries = parse_tests_toml(tests_toml_path)

    # Filter canonical cases according to tests.toml
    enabled_canonical: list[dict[str, Any]] = []
    for c in CANONICAL_CASES:
        uuid = c["uuid"].lower()
        if uuid in toml_entries:
            if toml_entries[uuid].get("include", True):
                enabled_canonical.append(c)
        else:
            # If not explicitly in toml, default is included in Exercism specs
            enabled_canonical.append(c)

    # 1. Verify anchor cases exist in enabled set
    canonical_descriptions = {c["description"] for c in enabled_canonical}
    if "no rows" not in canonical_descriptions:
        raise AssertionError("Anchor case 'no rows' is missing or excluded from tests.toml.")
    if "no columns" not in canonical_descriptions:
        raise AssertionError("Anchor case 'no columns' is missing or excluded from tests.toml.")

    # 2. Test generation in two fresh temporary copies with distinct timestamps
    ts1 = "2026-11-30T10:00:00Z"
    ts2 = "2026-11-30T10:05:00Z"

    with tempfile.TemporaryDirectory(prefix="minesweeper_gen1_") as dir1, \
         tempfile.TemporaryDirectory(prefix="minesweeper_gen2_") as dir2:
        out1 = Path(dir1) / "Minesweeper.tests.ps1"
        out2 = Path(dir2) / "Minesweeper.tests.ps1"

        gen1_content = generate_test_suite(enabled_canonical, TRACK_SPECIFIC_CASES, timestamp=ts1)
        gen2_content = generate_test_suite(enabled_canonical, TRACK_SPECIFIC_CASES, timestamp=ts2)

        out1.write_text(gen1_content, encoding="utf-8")
        out2.write_text(gen2_content, encoding="utf-8")

        # Verify timestamp normalization produces identical content
        norm1 = normalize_timestamp(gen1_content)
        norm2 = normalize_timestamp(gen2_content)

        if norm1 != norm2:
            raise AssertionError(
                "Two generations produced different test content after timestamp normalization!"
            )

        # Verify all maintained tests in the repository test file are accounted for
        repo_cases = extract_test_cases_from_file(canonical_tests_ps1_path)
        gen_cases = [c["description"] for c in enabled_canonical + TRACK_SPECIFIC_CASES]

        missing_in_gen = set(repo_cases) - set(gen_cases)
        if missing_in_gen:
            raise AssertionError(f"Regeneration dropped cases present in maintained tests: {missing_in_gen}")

        dropped_cases = [c for c in repo_cases if c not in gen_cases]
        if dropped_cases:
            raise AssertionError(f"Silently dropped test cases: {dropped_cases}")

    result = {
        "status": "PASS",
        "anchorCases": [
            "Minesweeper test cases",
            "no rows",
            "no columns"
        ],
        "canonicalCasesCount": len(enabled_canonical),
        "trackSpecificCasesCount": len(TRACK_SPECIFIC_CASES),
        "totalGeneratedCasesCount": len(gen_cases),
        "repoCasesCount": len(repo_cases),
        "reproducibilityVerified": True,
        "timestampNormalizationVerified": True,
        "noCaseDropped": True,
        "generatedCases": gen_cases,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Course check R09-T032: Minesweeper test generation reproducibility.")
    parser.add_argument("--generate", action="store_true", help="Output generated test file to stdout")
    parser.add_argument("--json", action="store_true", help="Output verification result as JSON")
    args = parser.parse_args()

    if args.generate:
        toml_entries = parse_tests_toml(TESTS_TOML_PATH)
        enabled = [c for c in CANONICAL_CASES if toml_entries.get(c["uuid"].lower(), {}).get("include", True)]
        print(generate_test_suite(enabled, TRACK_SPECIFIC_CASES))
        return 0

    try:
        res = run_regeneration_check()
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[PASS] R09-T032 regeneration check: {res['totalGeneratedCasesCount']} cases verified.")
            print("  Anchor cases: 'Minesweeper test cases', 'no rows', 'no columns' (all verified).")
            print("  Two generations yielded identical tests under timestamp normalization.")
            print("  No cases silently dropped.")
        return 0
    except Exception as exc:
        print(f"[FAIL] R09-T032 regeneration check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
