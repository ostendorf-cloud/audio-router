# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Checks that RouterCore imports only Foundation and Darwin.

Usage:
    python scripts/check_core_imports.py [dir]

Checks every *.swift below dir, default Sources/RouterCore. CoreImportTests checks the same.

A simple line check. It drops `//` comments and splits on `;`. It does not know block comments or
string literals, so an import spelled inside them is reported too. That fails closed: the Swift
test CoreImportTests is the exact check. Per statement it skips attributes (`@testable`) and an
access modifier (`public`), reads `import`, skips a kind word (`import struct Foundation.URL`) and
takes the module before the first `.`.

Exit codes: 0 clean, 1 a forbidden import, a missing directory or a directory without Swift file,
2 wrong usage.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

ALLOWED = frozenset({"Foundation", "Darwin"})
ACCESS = frozenset({"public", "package", "internal", "fileprivate", "private", "open"})
KINDS = frozenset({"struct", "class", "enum", "protocol", "typealias", "func", "let", "var"})
COMMENT = re.compile(r"//.*")
SPACE = re.compile(r"[ \t\n\r\f\v]+")


def imported_module(statement: str) -> str | None:
    """Returns the module a statement imports, or None when it is no import."""
    words = SPACE.split(statement)
    count = len(words)

    def word(index: int) -> str:
        return words[index] if index < count else ""

    k = 0
    while k < count and (words[k] == "" or words[k].startswith("@")):
        k += 1
    if word(k) in ACCESS:
        k += 1
    if word(k) != "import":
        return None
    k += 1
    if word(k) in KINDS and k < count - 1:
        k += 1
    return word(k).split(".", 1)[0]


def findings(path: Path) -> list[str]:
    """Returns one message per forbidden import in the file."""
    found = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for number, line in enumerate(text.split("\n"), start=1):
        for statement in COMMENT.sub("", line, count=1).split(";"):
            module = imported_module(statement)
            if module is not None and module not in ALLOWED:
                found.append(f"{path}:{number}: import {module}")
    return found


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) > 1:
        print("usage: check_core_imports.py [dir]", file=sys.stderr)
        return 2
    root = (args[0] if args else "") or "Sources/RouterCore"
    if not Path(root).is_dir():
        print(f"{root} is missing", file=sys.stderr)
        return 1
    files = sorted(path for path in Path(root).rglob("*.swift") if path.is_file())
    if not files:
        print(f"no Swift file in {root}", file=sys.stderr)
        return 1
    bad = False
    for path in files:
        for message in findings(path):
            print(message)
            bad = True
    if bad:
        print("RouterCore may import only Foundation and Darwin", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # The findings go to stdout and the summary to stderr: keep their order in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
