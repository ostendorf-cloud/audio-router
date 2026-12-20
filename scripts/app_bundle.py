# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Facts about the app bundle that more than one script needs.

The bundle is dist/audio-router.app. Its Info.plist carries ARFullVersion, the full version
(the Apple keys hold only digits and periods). The release zip is named after it.
"""

from __future__ import annotations

import plistlib
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

APP = Path("dist/audio-router.app")
VERSION_PATTERN = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+([-+][0-9A-Za-z.-]+)?$")


def read_plist(plist: Path) -> dict[str, object]:
    """Returns the top level dictionary of an Info.plist."""
    with plist.open("rb") as handle:
        return plistlib.load(handle)


def full_version(app: Path = APP) -> str:
    """Returns ARFullVersion of the app. Raises KeyError when the key is missing."""
    value = read_plist(app / "Contents" / "Info.plist")["ARFullVersion"]
    if not isinstance(value, str):
        raise KeyError("ARFullVersion is not a string")
    return value


def is_valid_version(version: str) -> bool:
    return VERSION_PATTERN.fullmatch(version) is not None


def zip_path(version: str) -> Path:
    return Path("dist") / f"audio-router-{version}-arm64.zip"


NOT_FOUND = 127


def run_tool(args: Sequence[str], **options) -> subprocess.CompletedProcess:
    """Runs subprocess.run. A tool that is not installed ends like it does in a shell.

    The message goes to stderr and the result has the code 127, so the caller handles it as a
    failing tool: a retry, a refusal or the code of the tool. Any other missing file, such as a
    missing working directory, is raised as it is. With check=True the code 127 raises
    CalledProcessError, as every other failing code does.
    """
    try:
        return subprocess.run(args, **options)
    except FileNotFoundError as error:
        if error.filename != args[0]:
            raise
        print(f"{args[0]}: command not found", file=sys.stderr)
        if options.get("check"):
            raise subprocess.CalledProcessError(NOT_FOUND, list(args)) from error
        piped = options.get("stdout") == subprocess.PIPE or options.get("capture_output")
        empty = "" if options.get("text") else b""
        return subprocess.CompletedProcess(args, NOT_FOUND, empty if piped else None, None)
