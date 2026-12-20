# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Checks that no AGENTS.md is longer than LIMIT lines.

Usage:
    python scripts/check_agents_md.py

An AGENTS.md is read by an agent at the start of every session, so it stays short. The files are
the ones git lists: tracked files and new files that are not ignored. Exits 0 when every file is
within the limit, 1 when one is not or no file exists, 2 on a wrong usage.

The limit replaces the check of the shared taskfile of the workflows repository, which is not
available anymore. It is set above the longest file of the repository when it was introduced.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

LIMIT = 120


def listed_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return sorted({path for path in result.stdout.split("\0") if path})


def too_long(root: Path, files: Sequence[str], limit: int = LIMIT) -> list[str]:
    """Returns one message per AGENTS.md that has more than limit lines."""
    problems = []
    for file in files:
        path = root / file
        if path.name != "AGENTS.md" or not path.is_file():
            continue
        count = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
        if count > limit:
            problems.append(f"{file}: {count} lines, at most {limit} are allowed")
    return problems


def main(argv: Sequence[str], root: Path | None = None) -> int:
    if argv:
        print("usage: check_agents_md.py", file=sys.stderr)
        return 2
    base = Path(__file__).resolve().parent.parent if root is None else root
    files = [f for f in listed_files(base) if Path(f).name == "AGENTS.md"]
    if not files:
        print("no AGENTS.md found, nothing was checked", file=sys.stderr)
        return 1
    problems = too_long(base, files)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"{len(files)} AGENTS.md file(s) are within {LIMIT} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
