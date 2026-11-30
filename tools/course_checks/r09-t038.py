#!/usr/bin/env python3
"""Config metadata & path-boundary checker for exercises/practice/isbn-verifier (R09-T038)."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile
from typing import Any


REQUIRED_ROLES = ("solution", "test", "example")
OPTIONAL_ROLES = ("editor",)
ALL_ROLES = REQUIRED_ROLES + OPTIONAL_ROLES


class MetadataCheckError(RuntimeError):
    """Raised when config.json metadata fails schema, boundary, or existence checks."""


def validate_exercise_metadata(exercise_dir: Path) -> dict[str, list[dict[str, str]]]:
    """Parse .meta/config.json `files` object, reject traversal/outside paths, and verify existence."""
    exercise_root = exercise_dir.resolve()
    config_path = exercise_root / ".meta" / "config.json"
    if not config_path.is_file():
        raise MetadataCheckError(f"Missing config.json at {config_path}")

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise MetadataCheckError(f"Invalid JSON in {config_path}: {exc}") from exc

    files_obj = config.get("files")
    if not isinstance(files_obj, dict):
        raise MetadataCheckError("config.json must contain a 'files' object.")

    for role in REQUIRED_ROLES:
        entries = files_obj.get(role)
        if not isinstance(entries, list) or not entries:
            raise MetadataCheckError(f"Required files.{role} must be a non-empty list.")

    resolved_roles: dict[str, list[dict[str, str]]] = {}
    for role in ALL_ROLES:
        if role not in files_obj:
            continue
        entries = files_obj[role]
        if not isinstance(entries, list):
            raise MetadataCheckError(f"files.{role} must be a list.")

        role_items: list[dict[str, str]] = []
        for raw_entry in entries:
            if not isinstance(raw_entry, str) or not raw_entry.strip():
                raise MetadataCheckError(f"files.{role} contains invalid empty/non-string entry: {raw_entry!r}")

            pure = PurePosixPath(raw_entry)
            if pure.is_absolute() or raw_entry.startswith("~"):
                raise MetadataCheckError(
                    f"files.{role} entry '{raw_entry}' must be relative to the exercise directory."
                )
            if ".." in pure.parts:
                raise MetadataCheckError(
                    f"files.{role} entry '{raw_entry}' contains parent traversal ('..') outside exercise."
                )

            candidate = (exercise_root / raw_entry).resolve()
            try:
                rel_inside = candidate.relative_to(exercise_root)
            except ValueError as exc:
                raise MetadataCheckError(
                    f"files.{role} entry '{raw_entry}' resolves outside exercise directory ({candidate})."
                ) from exc

            if not candidate.is_file():
                raise MetadataCheckError(
                    f"files.{role} entry '{raw_entry}' does not exist at {candidate}."
                )

            role_items.append(
                {
                    "declared": raw_entry,
                    "resolved_relative": rel_inside.as_posix(),
                }
            )
        resolved_roles[role] = role_items

    return resolved_roles


def test_invalid_metadata_fixtures(exercise_dir: Path) -> list[dict[str, Any]]:
    """Verify missing-reference, missing-test, and outside-exercise fixtures fail for the intended reason."""
    fixtures = [
        {
            "name": "missing_reference",
            "role": "example",
            "value": [".meta/MissingIsbnVerifier.example.ps1"],
            "expected_substring": "does not exist",
        },
        {
            "name": "missing_test",
            "role": "test",
            "value": ["MissingIsbnVerifier.tests.ps1"],
            "expected_substring": "does not exist",
        },
        {
            "name": "outside_exercise_path",
            "role": "editor",
            "value": ["../outside-exercise.ps1"],
            "expected_substring": "parent traversal",
        },
    ]

    results: list[dict[str, Any]] = []
    for fx in fixtures:
        with tempfile.TemporaryDirectory(prefix=f"r09-t038-{fx['name']}-") as tmp_root:
            tmp_exercise = Path(tmp_root) / exercise_dir.name
            shutil.copytree(exercise_dir, tmp_exercise, ignore=None)
            cfg_path = tmp_exercise / ".meta" / "config.json"
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg["files"][fx["role"]] = fx["value"]
            cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

            try:
                validate_exercise_metadata(tmp_exercise)
            except MetadataCheckError as exc:
                msg = str(exc)
                if fx["expected_substring"] not in msg:
                    raise MetadataCheckError(
                        f"Fixture '{fx['name']}' failed with unexpected message: {msg}"
                    ) from exc
                results.append(
                    {
                        "fixture": fx["name"],
                        "role": fx["role"],
                        "injected_value": fx["value"],
                        "failed_as_expected": True,
                        "message": msg,
                    }
                )
            else:
                raise MetadataCheckError(f"Fixture '{fx['name']}' unexpectedly passed validation!")

    return results


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / "exercises" / "practice" / "isbn-verifier"
    resolved = validate_exercise_metadata(exercise_dir)
    fixtures = test_invalid_metadata_fixtures(exercise_dir)
    print(
        f"[r09-t038] PASS: real config validated ({', '.join(resolved.keys())}); "
        f"invalid fixtures rejected ({len(fixtures)}/3)"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MetadataCheckError as err:
        print(f"[r09-t038] FAIL: {err}", file=sys.stderr)
        sys.exit(1)
