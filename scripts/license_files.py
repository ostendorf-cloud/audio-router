# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""The one place that names which files carry the license header, and how it looks.

The tasks check:license-headers and check:license-spdx and the fixing task
fix:license-headers all read the file set from here, so the presence check and the
identifier check cannot cover different files.

The header is two comment lines: the copyright line, then the SPDX line. AGENTS.md states
it. A shebang and the `// swift-tools-version:` line of Package.swift stay above it.

Covered: the files of a type that takes a comment on its first lines, listed by git
(tracked files and new files that are not ignored): Swift, shell, Python, TypeScript, JavaScript
and the git hooks.
Not covered, on purpose:

- YAML files, the Taskfile and the workflows: `addlicense` never checked them, and the
  release workflows are out of reach of the check task
- Vue and CSS files of apps/landing: their comment styles are not a line prefix
- types without a comment or where a comment changes behavior: JSON, lockfiles,
  Markdown, plain text, SVG, images, property list templates, license texts
- generated files that name themselves in their first lines
- empty files
- directories named testdata, node_modules or vendor
- the paths in EXEMPT_PATHS, each with its reason
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

# Paths that stay without a header, a directory prefix or a file. One reason each.
EXEMPT_PATHS: tuple[str, ...] = (
    # The legal texts are content, all rights reserved, and not under the license. See NOTICE.
    "apps/landing/app/legal",
)

HEAD_LINES = 5

COPYRIGHT = "Copyright 2026 Simon Ostendorf"

STYLE_BY_SUFFIX = {
    ".swift": "//",
    ".sh": "#",
    ".py": "#",
    ".ts": "//",
    ".mjs": "//",
    ".js": "//",
}
STYLE_BY_NAME = {"commit-msg": "#"}
SKIPPED_DIRECTORIES = ("testdata", "node_modules", "vendor", ".build")

SPDX = re.compile(r"SPDX-License-Identifier:[ \t]*([A-Za-z0-9.+-]+)")
GENERATED = re.compile(r"code generated|do not edit|@generated|auto-?generated", re.IGNORECASE)
CODING_COOKIE = re.compile(r"^[ \t\f]*#.*?coding[:=]")
TOOLS_VERSION = re.compile(r"^//[ \t]*swift-tools-version:")

PERMISSION = "Permission is hereby granted, free of charge, to any person obtaining a copy"
CONDITION = "the above copyright notice and this permission notice shall be included"


def exempt(path: str) -> bool:
    """True when the path is in EXEMPT_PATHS."""
    return any(path == entry or path.startswith(entry.rstrip("/") + "/") for entry in EXEMPT_PATHS)


def style_of(path: str) -> str | None:
    """Returns the comment style of the file type, or None when the type is not covered."""
    parts = path.split("/")
    name = parts[-1]
    if any(part in SKIPPED_DIRECTORIES for part in parts[:-1]):
        return None
    if exempt(path):
        return None
    if name in STYLE_BY_NAME:
        return STYLE_BY_NAME[name]
    return STYLE_BY_SUFFIX.get(Path(name).suffix)


def head_of(text: str) -> list[str]:
    return text.splitlines()[:HEAD_LINES]


def find_identifier(text: str) -> str | None:
    """Returns the identifier of the first SPDX line in the first lines, or None."""
    for line in head_of(text):
        match = SPDX.search(line)
        if match:
            return match[1]
    return None


def is_generated(text: str) -> bool:
    return any(GENERATED.search(line) for line in head_of(text))


def copyright_line(style: str) -> str:
    return f"{style} {COPYRIGHT}"


def spdx_line(style: str, identifier: str) -> str:
    return f"{style} SPDX-License-Identifier: {identifier}"


def has_copyright(text: str, style: str) -> bool:
    """True when the copyright line sits directly above the SPDX line in the first lines."""
    lines = [line.rstrip("\r") for line in head_of(text)]
    return any(
        SPDX.search(lines[index + 1]) is not None and lines[index] == copyright_line(style)
        for index in range(len(lines) - 1)
    )


def header_text(style: str, identifier: str) -> str:
    """Returns the header lines for a style, with the blank line that Swift needs."""
    lines = f"{copyright_line(style)}\n{spdx_line(style, identifier)}\n"
    return lines + "\n" if style == "//" else lines


def with_header(text: str, style: str, identifier: str) -> str:
    """Returns the text with the header on its first line the file type allows.

    A shebang, a Python coding line and the tools version line of Package.swift have to
    stay first, so the header goes after them. A file that has the SPDX line already gets
    the copyright line above it.
    """
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if "\r\n" in text else "\n"
    for number, line in enumerate(lines[:HEAD_LINES]):
        if SPDX.search(line):
            added = copyright_line(style) + newline
            return "".join(lines[:number]) + added + "".join(lines[number:])
    index = 0
    if lines and lines[0].startswith("#!"):
        index = 1
    if style == "#" and index < len(lines) and CODING_COOKIE.match(lines[index]) and index < 2:
        index += 1
    if style == "//" and index < len(lines) and TOOLS_VERSION.match(lines[index]):
        index += 1
    header = header_text(style, identifier)
    if newline == "\r\n":
        header = header.replace("\n", "\r\n")
    return "".join(lines[:index]) + header + "".join(lines[index:])


def listed_files(root: Path) -> list[str]:
    """Returns the files git lists: tracked ones and new ones that are not ignored."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return sorted(set(path for path in result.stdout.split("\0") if path))


def covered_files(root: Path) -> list[str]:
    """Returns the files that have to carry the header, as paths relative to root."""
    found = []
    for path in listed_files(root):
        full = root / path
        if style_of(path) is None or not full.is_file() or full.is_symlink():
            continue
        text = full.read_text(encoding="utf-8", errors="replace")
        if text.strip() and not is_generated(text):
            found.append(path)
    return found


def flatten(text: str) -> str:
    """Whitespace squeezed to single spaces, so a wrapped sentence still matches."""
    return re.sub(r" +", " ", re.sub(r"[\n\t]", " ", text))


def is_mit(text: str, first: str) -> bool:
    """True for the MIT text in its common forms, false for look-alikes."""
    if first == "MIT No Attribution":
        return False
    top = flatten("\n".join(text.split("\n")[:10]))
    everything = flatten(text).lower()
    return PERMISSION in top and CONDITION in everything and "good, not evil" not in everything


def identify(license_text: str) -> tuple[str | None, str, str]:
    """Returns the SPDX identifier of a license text, or None, and its two opening lines.

    The table is pinned. A text that is not in it is an error, never a guess, so a new
    license in a repository means a new row here.
    """
    text = license_text.replace("\r", "")
    opening = [line.strip() for line in text.split("\n") if line.strip()][:2]
    first = opening[0] if opening else ""
    second = opening[1] if len(opening) > 1 else ""
    if first == "Apache License":
        return ("Apache-2.0" if second == "Version 2.0, January 2004" else None), first, second
    return ("MIT" if is_mit(text, first) else None), first, second
