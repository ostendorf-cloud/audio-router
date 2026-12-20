# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Zips dist/audio-router.app to dist/audio-router-<version>-arm64.zip and verifies the zip.

Usage:
    python scripts/bundle_zip.py

This is `task bundle:zip`. Run it after bundle. The version is ARFullVersion of the app. The zip is
made with ditto, which keeps the seal. --norsrc and --noextattr keep AppleDouble ._ entries out of
the zip, they would break the seal after unzip. The listing of the zip must not hold
audio-router-proto, a ._ entry or __MACOSX. The zip is what users get, so it is unzipped into a
temporary folder and verify_signature.py checks the copy: its unzipped app must keep the seal (and
the ticket on a release). VERIFY_SIGNATURE and SIGNING_IDENTITY act as in that script. The last line
printed is the path of the zip.

Exit codes: 0 zipped and verified, 1 a failed check (or the code of a failing ditto or signature
check).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle
import verify_signature

APPLE_DOUBLE = re.compile(r"(^|/)\._|__MACOSX")


class Failure(Exception):
    """A failed check. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def ditto(*args: str) -> None:
    result = subprocess.run(["ditto", *args], check=False)
    if result.returncode != 0:
        raise Failure("", result.returncode)


def check_listing(names: Sequence[str]) -> None:
    if any("audio-router-proto" in name for name in names):
        raise Failure("the zip must not contain audio-router-proto")
    if any(APPLE_DOUBLE.search(name) for name in names):
        raise Failure("the zip must not contain AppleDouble or __MACOSX entries")


def make_zip() -> Path:
    try:
        version = app_bundle.full_version()
    except (OSError, KeyError) as error:
        raise Failure(f"cannot read ARFullVersion of {app_bundle.APP}: {error}") from error
    if not app_bundle.is_valid_version(version):
        raise Failure(f"invalid version {version}")
    zip_file = app_bundle.zip_path(version)
    zip_file.unlink(missing_ok=True)
    ditto("-c", "-k", "--norsrc", "--noextattr", "--keepParent", str(app_bundle.APP), str(zip_file))
    with zipfile.ZipFile(zip_file) as archive:
        check_listing(archive.namelist())

    check = Path(tempfile.mkdtemp(prefix="audio-router-zip."))
    try:
        ditto("-x", "-k", str(zip_file), str(check))
        code = verify_signature.main([str(check / "audio-router.app")])
        if code != 0:
            raise Failure("", code)
    finally:
        shutil.rmtree(check, ignore_errors=True)
    return zip_file


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        print("usage: bundle_zip.py", file=sys.stderr)
        return 2
    try:
        zip_file = make_zip()
    except Failure as failure:
        if str(failure):
            print(failure, file=sys.stderr)
        return failure.code
    except (FileNotFoundError, zipfile.BadZipFile) as error:
        print(f"cannot make the zip: {error}", file=sys.stderr)
        return 1
    print(zip_file)
    return 0


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
