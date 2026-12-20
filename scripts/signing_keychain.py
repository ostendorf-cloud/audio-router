# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Creates or removes the temporary keychain that holds the Developer ID Application certificate.

Usage:
    python scripts/signing_keychain.py create
    python scripts/signing_keychain.py delete

It runs on a release runner. The release workflow calls it, see .github/workflows/app-release.yaml.

Environment:
    SIGNING_KEYCHAIN       path of the keychain file to create or remove. delete does nothing
                           without it.
    APPLE_CERT_P12_BASE64  create: base64 of the .p12 with the certificate, its key and the
                           intermediate. White space in it is ignored, the padding
                           is required.
    APPLE_CERT_PASSWORD    create: password of the .p12.
    SIGNING_IDENTITY       create: the identity the keychain must hold,
                           "Developer ID Application: ...".
    RUNNER_TEMP            base folder of the decoded .p12, else TMPDIR, else /tmp.

The keychain password is random per run and never leaves this script. The decoded .p12 lives in a
folder only this user can read and is removed on every exit. delete also removes such folders left
by a killed run, from this script and from notarize.py. No value of a secret is ever printed.

Exit codes: 0 done, 1 a refusal or a failing step (the code of a failing security), 2 wrong usage.
"""

from __future__ import annotations

import base64
import binascii
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle

DEVELOPER_ID_PREFIX = "Developer ID Application: "
REQUIRED = ("SIGNING_KEYCHAIN", "APPLE_CERT_P12_BASE64", "APPLE_CERT_PASSWORD", "SIGNING_IDENTITY")
WORK_PREFIX = "audio-router-signing."


class Failure(Exception):
    """A refusal. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def base_directory() -> str:
    base = os.environ.get("RUNNER_TEMP") or os.environ.get("TMPDIR") or "/tmp"
    return base.removesuffix("/")


def security(*args: str, capture: bool = False, quiet: bool = False) -> str:
    """Runs security. A failing call raises Failure with the code of the tool."""
    result = app_bundle.run_tool(
        ["security", *args],
        stdout=subprocess.PIPE if capture or quiet else None,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise Failure("", result.returncode)
    return result.stdout if capture else ""


def user_keychains() -> list[str]:
    keychains = []
    for line in security("list-keychains", "-d", "user", capture=True).splitlines():
        line = line.strip().removeprefix('"').removesuffix('"')
        if line:
            keychains.append(line)
    return keychains


def create() -> None:
    for name in REQUIRED:
        # Names only. The value is never printed.
        if not os.environ.get(name):
            raise Failure(f"{name} is empty: a signed release needs it")
    identity = os.environ["SIGNING_IDENTITY"]
    keychain = os.environ["SIGNING_KEYCHAIN"]
    if not identity.startswith(DEVELOPER_ID_PREFIX):
        raise Failure(
            f"SIGNING_IDENTITY must name a Developer ID Application identity, got '{identity}'"
        )
    if os.path.lexists(keychain):
        raise Failure(f"{keychain} exists already")

    os.umask(0o077)
    work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=base_directory()))
    try:
        p12 = work / "certificate.p12"
        try:
            decoded = base64.b64decode(
                "".join(os.environ["APPLE_CERT_P12_BASE64"].split()), validate=True
            )
        except (binascii.Error, ValueError) as error:
            raise Failure("APPLE_CERT_P12_BASE64 is not valid base64") from error
        descriptor = os.open(p12, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(decoded)
        if not decoded:
            raise Failure("APPLE_CERT_P12_BASE64 decodes to an empty file")

        password = secrets.token_hex(32)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::add-mask::{password}", flush=True)

        security("create-keychain", "-p", password, keychain)
        # Lock after six hours, longer than any job, and on sleep.
        security("set-keychain-settings", "-lut", "21600", keychain)
        security("unlock-keychain", "-p", password, keychain)
        # -T lets codesign use the key without a prompt. No -A, so no other tool gets that.
        security(
            "import",
            str(p12),
            "-k",
            keychain,
            "-f",
            "pkcs12",
            "-P",
            os.environ["APPLE_CERT_PASSWORD"],
            "-T",
            "/usr/bin/codesign",
        )
        p12.unlink()
        # Without the partition list codesign would wait for a dialog nobody answers. The output
        # lists key attributes only, it is dropped to keep the log short.
        security(
            "set-key-partition-list",
            "-S",
            "apple-tool:,apple:",
            "-s",
            "-k",
            password,
            keychain,
            quiet=True,
        )

        # Put the keychain first in the user search list and keep the others.
        security("list-keychains", "-d", "user", "-s", keychain, *user_keychains())

        identities = security("find-identity", "-v", "-p", "codesigning", keychain, capture=True)
        print(identities.rstrip("\n"))
        if f'"{identity}"' not in identities:
            raise Failure(f"the keychain holds no valid code signing identity '{identity}'")
        print(f"keychain ready: {keychain}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def delete() -> None:
    failed = False
    keychain = os.environ.get("SIGNING_KEYCHAIN", "")
    if keychain and os.path.lexists(keychain):
        try:
            security("delete-keychain", keychain)
        except Failure:
            failed = True
    for directory in sorted(Path(base_directory()).glob(f"{WORK_PREFIX}*")):
        try:
            shutil.rmtree(directory)
        except OSError as error:
            print(f"cannot remove {directory}: {error.strerror}", file=sys.stderr)
            failed = True
    if failed:
        raise Failure("cleanup failed, see above")
    print("signing keychain and key files removed")


def exit_on_signal(number: int, frame: object) -> None:
    """Turns SIGTERM and SIGHUP into an exit, so the finally block removes the key files."""
    raise SystemExit(128 + number)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0] not in ("create", "delete"):
        print("usage: signing_keychain.py create|delete", file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, exit_on_signal)
    signal.signal(signal.SIGHUP, exit_on_signal)
    try:
        create() if args[0] == "create" else delete()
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
