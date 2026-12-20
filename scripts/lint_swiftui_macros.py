# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Fails when a Swift file uses a macro whose compiler plugin ships with Xcode only.

Usage:
    python scripts/lint_swiftui_macros.py [dir]

Checks every *.swift below dir, default Sources.

The Command Line Tools have no SwiftUIMacros, PreviewsMacros or FoundationMacros plugin, so such a
file does not build there (issue 58). @Observable and @ObservationIgnored come from the
ObservationMacros plugin of the Command Line Tools and are fine. @Bindable is a property wrapper,
not a macro.

A simple line check: it drops `//` comments. It does not know block comments or string literals,
so a macro spelled inside them is reported too. That fails closed. A name matches only with its
sigil (@ or #) and as a whole word, optionally module qualified. So the Foundation types Predicate
and Expression, Bundle, a property wrapper like @StateObject and #if pass.

Exit codes: 0 clean, 1 a macro was found, 2 dir is not a directory or holds no Swift file.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

# The macros of the macOS 27 SDK that need a plugin missing from the Command Line Tools, as
# (name, plugin). Found with: grep -rn 'externalMacro' in the swiftinterface files of every
# framework of the SDK. Names starting with an underscore are internal helpers the public macros
# expand to, and are not listed. Macros of frameworks the app does not import (SwiftData,
# AppIntents, TipKit, FoundationModels, ...) are not listed either. Add them when a source file
# imports such a framework.
MACROS = (
    ("@State", "SwiftUIMacros"),
    ("@Entry", "SwiftUIMacros"),
    ("@Animatable", "SwiftUIMacros"),
    ("@AnimatableIgnored", "SwiftUIMacros"),
    ("@Previewable", "PreviewsMacros"),
    ("#Preview", "PreviewsMacros"),
    ("#Predicate", "FoundationMacros"),
    ("#Expression", "FoundationMacros"),
    ("#bundle", "FoundationMacros"),
)

COMMENT = re.compile(r"//.*")


def pattern_of(name: str) -> re.Pattern[str]:
    # The sigil, an optional module prefix, the macro name, then no further identifier character.
    # So @StateObject passes and @SwiftUI.State fails.
    return re.compile(
        r"(^|[^A-Za-z0-9_])"
        + re.escape(name[0])
        + r"((SwiftUI|SwiftUICore|Foundation)[.])?"
        + re.escape(name[1:])
        + r"([^A-Za-z0-9_]|$)"
    )


PATTERNS = tuple((name, plugin, pattern_of(name)) for name, plugin in MACROS)


def findings(path: Path, label: str) -> list[str]:
    """Returns one message per macro use in the file, in line order."""
    found = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for number, line in enumerate(text.split("\n"), start=1):
        code = COMMENT.sub("", line, count=1)
        for name, plugin, pattern in PATTERNS:
            if pattern.search(code):
                found.append(
                    f"{label}:{number}: {name} is a macro of the {plugin} plugin, "
                    "which ships with Xcode only. The Command Line Tools cannot build it."
                )
    return found


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) > 1:
        print("usage: lint_swiftui_macros.py [dir]", file=sys.stderr)
        return 2
    root = (args[0] if args else "") or "Sources"
    if not Path(root).is_dir():
        print(f"lint-swiftui-macros: {root} is not a directory", file=sys.stderr)
        return 2
    files = sorted(path for path in Path(root).rglob("*.swift") if path.is_file())
    if not files:
        print(f"lint-swiftui-macros: no Swift file in {root}", file=sys.stderr)
        return 2
    bad = False
    for path in files:
        for message in findings(path, str(path)):
            print(message)
            bad = True
    if bad:
        print(
            f"SwiftUI macros are not allowed in {root}: the app must build with the "
            "Command Line Tools. See AGENTS.md.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    # The findings go to stdout and the summary to stderr: keep their order in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
