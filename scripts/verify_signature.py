# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Verifies the signature of an app bundle. Run by `task bundle:verify` and `task bundle:zip`.

Usage:
    python scripts/verify_signature.py <path to .app>

Environment:
    VERIFY_SIGNATURE  any (default): a valid strict signature, ad hoc or not, with the hardened
                      runtime and exactly the entitlements of Resources/AudioRouter.entitlements.
                      Local builds use it.
                      developer-id: any, plus a Developer ID Application authority chain and a
                      secure timestamp.
                      notarized: developer-id, plus Gatekeeper (spctl) accepts it as notarized and
                      the stapled ticket validates. The release workflow uses the last two.
    SIGNING_IDENTITY  optional. With developer-id or notarized, the leaf authority must equal it.

The entitlements are read with plistlib and compared as dictionaries, so key order and whitespace
do not matter. No plutil is needed.

Exit codes: 0 the signature is ok, 1 a check failed (or the code of a failing codesign), 2 wrong
usage or an unknown level.
"""

from __future__ import annotations

import json
import os
import plistlib
import re
import subprocess
import sys
import xml.parsers.expat
from collections.abc import Sequence
from pathlib import Path

import app_bundle

ROOT = Path(__file__).resolve().parents[1]
ENTITLEMENTS = ROOT / "Resources" / "AudioRouter.entitlements"
LEVELS = ("any", "developer-id", "notarized")
RUNTIME_FLAG = re.compile(
    r"^CodeDirectory .*flags=0x[0-9a-f]+\([^)\n]*runtime[^)\n]*\)", re.MULTILINE
)
DEVELOPER_ID_PREFIX = "Developer ID Application: "


class Failure(Exception):
    """A failed check. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def signed_entitlements(app: str) -> tuple[str, dict[str, object]]:
    """Returns the entitlements text codesign prints and its parsed dictionary."""
    result = app_bundle.run_tool(
        ["codesign", "-d", "--entitlements", "-", "--xml", app],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    text = result.stdout.decode("utf-8", errors="replace")
    if not text.strip():
        return text, {}
    try:
        parsed = plistlib.loads(result.stdout)
    except (plistlib.InvalidFileException, xml.parsers.expat.ExpatError, ValueError) as error:
        raise Failure("cannot read the signed entitlements") from error
    return text, parsed


def as_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, default=str, separators=(",", ":"))


def verify(app: str, level: str, identity: str) -> str:
    """Runs the checks of level. Returns the text of the success line."""
    result = app_bundle.run_tool(
        ["codesign", "--verify", "--deep", "--strict", "--verbose=2", app], check=False
    )
    if result.returncode != 0:
        raise Failure("", result.returncode)

    described = app_bundle.run_tool(
        ["codesign", "-dvv", app], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False
    )
    if described.returncode != 0:
        raise Failure("", described.returncode)
    info = described.stdout.decode("utf-8", errors="replace")
    if RUNTIME_FLAG.search(info) is None:
        raise Failure("the signature has no hardened runtime flag")

    # The signed entitlements must equal the file, so no key slips in, the sandbox included.
    signed, got = signed_entitlements(app)
    if "com.apple.security.app-sandbox" in signed:
        raise Failure("the signature carries the sandbox entitlement")
    with ENTITLEMENTS.open("rb") as handle:
        want = plistlib.load(handle)
    # Compare as JSON text, so a number is not a boolean (1 == True) and key order is free.
    if as_json(got) != as_json(want):
        raise Failure(
            f"the signed entitlements {as_json(got)} differ from "
            f"Resources/AudioRouter.entitlements {as_json(want)}"
        )

    if level == "any":
        return f"signature ok ({level})"

    lines = info.splitlines()
    if any(line.startswith("Signature=adhoc") for line in lines):
        raise Failure("the signature is ad hoc, expected Developer ID")
    leaf = next((line[len("Authority=") :] for line in lines if line.startswith("Authority=")), "")
    if not leaf.startswith(DEVELOPER_ID_PREFIX):
        raise Failure(f"the leaf authority is '{leaf}', expected Developer ID Application")
    if identity and leaf != identity:
        raise Failure(f"the leaf authority is '{leaf}', expected '{identity}'")
    if "Authority=Developer ID Certification Authority" not in lines:
        raise Failure("the chain has no Developer ID Certification Authority")
    if "Authority=Apple Root CA" not in lines:
        raise Failure("the chain has no Apple Root CA")
    if not any(line.startswith("Timestamp=") for line in lines):
        raise Failure("the signature has no secure timestamp")

    if level == "developer-id":
        return f"signature ok ({level}: {leaf})"

    spctl = app_bundle.run_tool(
        ["spctl", "-a", "-vvv", "-t", "exec", app],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    assessment = spctl.stdout.decode("utf-8", errors="replace").rstrip("\n")
    if spctl.returncode != 0:
        raise Failure(f"Gatekeeper rejects the app: {assessment}")
    print(assessment)
    if "source=Notarized Developer ID" not in assessment.splitlines():
        raise Failure("Gatekeeper does not see a notarized Developer ID app")
    stapler = app_bundle.run_tool(["xcrun", "stapler", "validate", app], check=False)
    if stapler.returncode != 0:
        raise Failure("the stapled notarization ticket does not validate")
    return f"signature ok ({level}: {leaf})"


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: verify_signature.py <path to .app>", file=sys.stderr)
        return 2
    app = args[0].removesuffix("/")
    level = os.environ.get("VERIFY_SIGNATURE") or "any"
    if level not in LEVELS:
        print(
            f"VERIFY_SIGNATURE must be any, developer-id or notarized, got '{level}'",
            file=sys.stderr,
        )
        return 2
    try:
        message = verify(app, level, os.environ.get("SIGNING_IDENTITY", ""))
    except Failure as failure:
        if str(failure):
            print(failure, file=sys.stderr)
        return failure.code
    except OSError as error:
        print(f"{error.filename or ''}: {error.strerror or error}".lstrip(": "), file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
