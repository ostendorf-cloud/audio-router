# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Checks that every source file starts with the license header, or writes the missing lines.

Usage:
    python scripts/check_license_headers.py
    python scripts/check_license_headers.py --fix

The header is the copyright line `Copyright 2026 Simon Ostendorf` directly above the SPDX
line, both in the first five lines, in the comment style of the file type. Without an
argument the script only reads. It prints one line for each file that lacks one of the two
lines and exits 1. With --fix it adds what is missing, with the identifier of LICENSE, and
exits 0. Exits 2 when the usage is wrong or LICENSE is missing or not recognized.

The file set is scripts/license_files.py. An empty set fails instead of passing. This
check looks for the lines only. check_license_spdx.py checks that the SPDX line names the
license.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import license_files


def problem_of(text: str, style: str) -> str | None:
    """Returns what the first lines of a file lack, or None when the header is complete."""
    if license_files.find_identifier(text) is None:
        return "no SPDX-License-Identifier line in the first 5 lines"
    if not license_files.has_copyright(text, style):
        return f"no '{license_files.copyright_line(style)}' line directly above the SPDX line"
    return None


def missing_header(root: Path, files: Sequence[str]) -> dict[str, str]:
    """Returns the files without the complete header, each with what it lacks."""
    missing = {}
    for file in files:
        style = license_files.style_of(file)
        if style is None:
            continue
        with (root / file).open(encoding="utf-8", errors="replace", newline="") as handle:
            problem = problem_of(handle.read(), style)
        if problem is not None:
            missing[file] = problem
    return missing


def add_headers(root: Path, files: Sequence[str], identifier: str) -> None:
    for file in files:
        path = root / file
        with path.open(encoding="utf-8", newline="") as handle:
            text = handle.read()
        style = license_files.style_of(file)
        if style is None:
            continue
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(license_files.with_header(text, style, identifier))


def main(argv: Sequence[str], root: Path | None = None) -> int:
    if list(argv) not in ([], ["--fix"]):
        print("usage: check_license_headers.py [--fix]", file=sys.stderr)
        return 2
    base = Path(__file__).resolve().parent.parent if root is None else root
    license_path = base / "LICENSE"
    if not license_path.is_file():
        print(f"LICENSE not found at {license_path}", file=sys.stderr)
        return 2
    identifier, first, second = license_files.identify(license_path.read_text(encoding="utf-8"))
    if identifier is None:
        print(f"LICENSE is not recognized: opens with '{first}' / '{second}'.", file=sys.stderr)
        return 2

    files = license_files.covered_files(base)
    if not files:
        print("no file matched scripts/license_files.py, nothing was checked", file=sys.stderr)
        return 1
    missing = missing_header(base, files)
    if argv:
        add_headers(base, list(missing), identifier)
        print(f"{len(missing)} of {len(files)} file(s) got the header with {identifier}")
        return 0
    for file, problem in missing.items():
        print(f"{file}: {problem}", file=sys.stderr)
    if missing:
        print(f"{len(missing)} of {len(files)} file(s) lack the header", file=sys.stderr)
        return 1
    print(f"{len(files)} file(s) carry the header")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
