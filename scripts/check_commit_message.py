#!/usr/bin/env python3
"""Enforce the ``[category] short description`` commit-message convention.

Run as a ``commit-msg`` pre-commit hook. The convention and the category list
are documented in ``CLAUDE.md``.

Examples
--------
Accepted::

    [feature] add unicycle kinematics model
    [fix] clip Voronoi cells to domain before centroid computation

Rejected::

    add unicycle model          (no category)
    [feat] add unicycle model   (unknown category)
    [feature] Added the model.  (not imperative, trailing period)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CATEGORIES = (
    "feature",
    "fix",
    "refactor",
    "perf",
    "docs",
    "test",
    "style",
    "ci",
    "build",
    "chore",
)

MAX_SUBJECT_LENGTH = 72

SUBJECT_PATTERN = re.compile(rf"^\[({'|'.join(CATEGORIES)})\] (.+)$")

# Commits git creates itself; these do not follow the convention.
EXEMPT_PREFIXES = ("Merge ", "Revert ", "fixup!", "squash!")


def main() -> int:
    """Validate the commit message file passed as ``argv[1]``."""
    if len(sys.argv) < 2:
        print("usage: check_commit_message.py <commit-msg-file>", file=sys.stderr)
        return 2

    message = Path(sys.argv[1]).read_text(encoding="utf-8")
    lines = [line for line in message.splitlines() if not line.startswith("#")]
    subject = lines[0].strip() if lines else ""

    if not subject:
        print("Commit message is empty.", file=sys.stderr)
        return 1

    if subject.startswith(EXEMPT_PREFIXES):
        return 0

    match = SUBJECT_PATTERN.match(subject)
    if match is None:
        print(f"Invalid commit subject:\n\n    {subject}\n", file=sys.stderr)
        print("Expected:  [category] short imperative description", file=sys.stderr)
        print(f"Categories: {', '.join(CATEGORIES)}", file=sys.stderr)
        return 1

    description = match.group(2)
    problems = []

    if len(subject) > MAX_SUBJECT_LENGTH:
        problems.append(
            f"subject is {len(subject)} characters, limit is {MAX_SUBJECT_LENGTH}"
        )
    if description.endswith("."):
        problems.append("subject must not end with a period")
    if description[:1].isupper():
        problems.append("description should start lowercase (it follows the category)")

    if problems:
        print(f"Commit subject:\n\n    {subject}\n", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
