# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Checks dist/audio-router.app: plist keys, signature, runtime, entitlements, arm64 only, no
prototype.

Usage:
    python scripts/bundle_verify.py

This is `task bundle:verify`. Run it after bundle. The signature part is verify_signature.py, so
VERIFY_SIGNATURE=developer-id or notarized adds the release checks and SIGNING_IDENTITY pins the
leaf authority, see that script.

Environment:
    RELEASE_TAG  optional, set on a release run only. ARFullVersion must equal it without the v.

The checks, in order: plutil -lint of Info.plist, the signature, LSUIElement true,
LSMinimumSystemVersion 14.2, a non-empty NSAudioCaptureUsageDescription, numeric Apple versions
(Apple allows only digits and periods in both Apple keys, ARFullVersion carries the full version),
RELEASE_TAG, the icon and the menu bar PNGs, Contents/MacOS holding only the executable, no
audio-router-proto anywhere in the bundle (a renamed copy of the prototype is not covered) and
`lipo -archs` equal to arm64. The Info.plist keys are read with plistlib.

Exit codes: 0 every check passed, 1 a check failed (or the code of a failing plutil, codesign or
lipo).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import app_bundle
import verify_signature

NUMERIC = re.compile(r"[0-9]+(\.[0-9]+){0,2}")
STATES = ("off", "running", "warning", "error")


class Failure(Exception):
    """A failed check. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def text_key(plist: dict[str, object], key: str) -> str:
    value = plist.get(key)
    if isinstance(value, str):
        return value
    raise Failure(f"{key} is missing from Info.plist")


def files_below(directory: Path) -> list[Path]:
    """Lists the regular files below directory, like find -type f."""
    found = []
    for root, _, names in os.walk(directory):
        for name in names:
            path = Path(root) / name
            if path.is_file() and not path.is_symlink():
                found.append(path)
    return sorted(found)


def names_with_prototype(app: Path) -> list[Path]:
    """Lists every path of the bundle whose name holds audio-router-proto."""
    found = []
    for root, directories, names in os.walk(app):
        for name in [*directories, *names]:
            if "audio-router-proto" in name:
                found.append(Path(root) / name)
    return sorted(found)


def check(app: Path) -> None:
    plist_path = app / "Contents" / "Info.plist"
    result = app_bundle.run_tool(["plutil", "-lint", str(plist_path)], check=False)
    if result.returncode != 0:
        raise Failure("", result.returncode)
    code = verify_signature.main([str(app)])
    if code != 0:
        raise Failure("", code)

    plist = app_bundle.read_plist(plist_path)
    if plist.get("LSUIElement") is not True:
        raise Failure("LSUIElement is not true")
    if plist.get("LSMinimumSystemVersion") != "14.2":
        raise Failure("LSMinimumSystemVersion is not 14.2")
    if not text_key(plist, "NSAudioCaptureUsageDescription"):
        raise Failure("NSAudioCaptureUsageDescription is empty")
    # RELEASE_TAG is set on a release run only.
    short = text_key(plist, "CFBundleShortVersionString")
    build = text_key(plist, "CFBundleVersion")
    full = text_key(plist, "ARFullVersion")
    if NUMERIC.fullmatch(short) is None:
        raise Failure(f"CFBundleShortVersionString {short} is not numeric")
    if NUMERIC.fullmatch(build) is None:
        raise Failure(f"CFBundleVersion {build} is not numeric")
    tag = os.environ.get("RELEASE_TAG", "")
    if tag and full != tag.removeprefix("v"):
        raise Failure(f"ARFullVersion {full} differs from release tag {tag}")
    executable = text_key(plist, "CFBundleExecutable")

    resources = app / "Contents" / "Resources"
    if not (resources / "AppIcon.icns").is_file():
        raise Failure("AppIcon.icns is missing")
    for state in STATES:
        for name in (f"menubar-{state}.png", f"menubar-{state}@2x.png"):
            if not (resources / name).is_file():
                raise Failure(f"{name} is missing")
    binary = app / "Contents" / "MacOS" / executable
    if files_below(app / "Contents" / "MacOS") != [binary]:
        raise Failure(f"Contents/MacOS must hold only {executable}")
    found = names_with_prototype(app)
    if found:
        raise Failure("audio-router-proto is in the bundle: " + "\n".join(str(p) for p in found))
    lipo = app_bundle.run_tool(
        ["lipo", "-archs", str(binary)], stdout=subprocess.PIPE, text=True, check=False
    )
    if lipo.returncode != 0:
        raise Failure("", lipo.returncode)
    archs = lipo.stdout.rstrip("\n")
    print(f"archs: {archs}")
    if archs != "arm64":
        raise Failure("expected only arm64")


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        print("usage: bundle_verify.py", file=sys.stderr)
        return 2
    try:
        check(app_bundle.APP)
    except Failure as failure:
        if str(failure):
            print(failure, file=sys.stderr)
        return failure.code
    except FileNotFoundError as error:
        print(f"{error.filename}: not found", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
