# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Checks that the committed wordmarks are what scripts/wordmark.py writes.

Usage:
    python scripts/check_wordmark.py

The copies are in .github/assets (README) and apps/docs/public (docs logo). Exits 0 when every
copy is equal, 1 when one differs or is missing, 2 on a wrong usage.
"""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import wordmark

NAME = "audio-router"
COPIES = (".github/assets", "apps/docs/public")


def differing(root: Path, copies: Sequence[str] = COPIES) -> list[str]:
    """Returns one message per committed wordmark that differs from the generated one."""
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        written = wordmark.write(NAME, Path(tmp))
        for directory in copies:
            for path in written:
                target = root / directory / path.name
                if not target.is_file():
                    problems.append(f"{directory}/{path.name} is missing")
                elif target.read_bytes() != path.read_bytes():
                    problems.append(f"{directory}/{path.name} differs from scripts/wordmark.py")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    problems = differing(Path(__file__).resolve().parent.parent)
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print("the wordmarks are what scripts/wordmark.py writes")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
