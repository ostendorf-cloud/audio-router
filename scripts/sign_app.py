# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Signs an app bundle with the hardened runtime and Resources/AudioRouter.entitlements.

Usage:
    python scripts/sign_app.py <path to .app>

Environment:
    SIGNING_IDENTITY  a "Developer ID Application: <name> (<team id>)" identity. Signs with it and
                      a secure timestamp. Empty or unset signs ad hoc, for local builds and pull
                      requests.
    SIGNING_KEYCHAIN  optional keychain file that holds the identity (codesign --keychain).
    SIGNING_REQUIRED  true refuses the ad hoc fallback: an empty SIGNING_IDENTITY fails. The
                      release workflow sets it. Default false.

Nested code (frameworks, libraries, plug-ins, helper apps) is signed first, deepest first, then the
app itself. Apple advises against `codesign --sign --deep`, so this script does not use it.

Exit codes: 0 signed and verified, 1 a refusal or a failing codesign (its own code), 2 wrong usage.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

import app_bundle

ROOT = Path(__file__).resolve().parents[1]
ENTITLEMENTS = ROOT / "Resources" / "AudioRouter.entitlements"
NESTED_SUFFIXES = (".framework", ".dylib", ".bundle", ".appex", ".xpc", ".app", ".so")
DEVELOPER_ID_PREFIX = "Developer ID Application: "


class Failure(Exception):
    """A refusal. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def nested_code(directory: Path) -> Iterator[Path]:
    """Yields nested code below directory, the contents of a directory before the directory."""
    with os.scandir(directory) as entries:
        children = sorted(entries, key=lambda entry: entry.name)
    for child in children:
        if child.is_dir(follow_symlinks=False):
            yield from nested_code(Path(child.path))
        if child.name.endswith(NESTED_SUFFIXES):
            yield Path(child.path)


def codesign(*args: str) -> None:
    result = app_bundle.run_tool(["codesign", *args], check=False)
    if result.returncode != 0:
        raise Failure("", result.returncode)


def sign(app: str) -> None:
    if not (Path(app) / "Contents").is_dir():
        raise Failure(f"not an app bundle: {app}")
    if not ENTITLEMENTS.is_file():
        raise Failure(f"missing {ENTITLEMENTS}")

    identity = os.environ.get("SIGNING_IDENTITY", "")
    required = os.environ.get("SIGNING_REQUIRED") or "false"
    if required not in ("true", "false"):
        raise Failure(f"SIGNING_REQUIRED must be true or false, got '{required}'")

    if not identity:
        if required == "true":
            raise Failure(
                "SIGNING_REQUIRED is true and SIGNING_IDENTITY is empty: refusing to sign ad hoc"
            )
        print("signing ad hoc (SIGNING_IDENTITY is empty)")
        sign_args = ["--sign", "-", "--timestamp=none"]
    else:
        if not identity.startswith(DEVELOPER_ID_PREFIX):
            raise Failure(
                f"SIGNING_IDENTITY must name a Developer ID Application identity, got '{identity}'"
            )
        print(f"signing with {identity}")
        sign_args = ["--sign", identity, "--timestamp"]
        if os.environ.get("SIGNING_KEYCHAIN"):
            sign_args += ["--keychain", os.environ["SIGNING_KEYCHAIN"]]

    # Entitlements belong to the main executable only. Nested code inherits nothing from this list.
    for nested in nested_code(Path(app) / "Contents"):
        codesign("--force", "--options", "runtime", *sign_args, str(nested))
    codesign(
        "--force", "--options", "runtime", "--entitlements", str(ENTITLEMENTS), *sign_args, app
    )
    codesign("--verify", "--deep", "--strict", "--verbose=2", app)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: sign_app.py <path to .app>", file=sys.stderr)
        return 2
    app = args[0].removesuffix("/")
    try:
        sign(app)
    except Failure as failure:
        if str(failure):
            print(failure, file=sys.stderr)
        return failure.code
    except OSError as error:
        print(f"{error.filename or ''}: {error.strerror or error}".lstrip(": "), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
