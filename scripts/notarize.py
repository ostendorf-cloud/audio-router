# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Submits a zip of the signed app to Apple's notary service, polls and staples the ticket.

Usage:
    python scripts/notarize.py <zip> <path to .app>

Run by `task bundle:notarize`. Zip the app again afterwards: the zip that was submitted does not
carry the ticket.

The zip is uploaded without --wait. The script then polls `notarytool info` every
NOTARY_POLL_INTERVAL seconds until the status is no longer In Progress or NOTARY_TIMEOUT is used
up. The limit counts the slept seconds, so the real time is a little longer. app-release.yaml
sizes its job timeout from it: the default 45m plus the other steps of the job (about 30m) fit the
75 minutes of that job. The waits run through the `sleep` tool, so a test can replace it.

A timeout prints the submission id, says it may still be processing and exits 1. The notary
service keeps processing. A rerun continues that submission with NOTARY_SUBMISSION_ID instead of
uploading again. Caveat: a stapled ticket belongs to the signed code of the submitted zip. A rerun
that builds and signs the app again may produce other code, and the ticket of the old id then does
not match it. The id only helps when the app is the same.

Environment, an App Store Connect team API key:
    APPLE_NOTARY_KEY_ID         key id.
    APPLE_NOTARY_ISSUER_ID      issuer id.
    APPLE_NOTARY_KEY_P8_BASE64  base64 of the .p8 private key file. White space in it is ignored,
                                the padding is required.
    NOTARY_TIMEOUT              optional limit of the polling, default 45m. An integer with an
                                optional suffix s, m or h (seconds without one).
    NOTARY_POLL_INTERVAL        optional seconds between two polls, at least 1, default 30.
    NOTARY_SUBMISSION_ID        optional id of an earlier submission (a UUID, not a secret). The
                                zip is not uploaded, that submission is polled.
    RUNNER_TEMP                 base folder of the decoded key, else TMPDIR, else /tmp.

The key file is written with mode 0600 into a folder only this user can read and removed on every
exit. No value of a secret is ever printed. On a rejection the notary log is printed: it holds the
findings for the submitted files and no credential. notarytool prints JSON, which is read with
the json module.

Exit codes: 0 notarized and stapled, 1 a refusal, a rejection, a timeout or a failing step (the
code of a failing stapler), 2 wrong usage.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle

REQUIRED = ("APPLE_NOTARY_KEY_ID", "APPLE_NOTARY_ISSUER_ID", "APPLE_NOTARY_KEY_P8_BASE64")
UUID = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
DURATION = re.compile(r"([0-9]+)([smh]?)")
UNITS = {"": 1, "s": 1, "m": 60, "h": 3600}
WORK_PREFIX = "audio-router-signing."
MAX_POLL_ERRORS = 5


class Failure(Exception):
    """A refusal. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def seconds(text: str, name: str) -> int:
    """Seconds of a duration such as 90, 90s, 45m or 1h. name is the variable for the error."""
    found = DURATION.fullmatch(text)
    if found is None:
        raise Failure(f"{name} is not a duration like 90s, 45m or 1h")
    return int(found.group(1)) * UNITS[found.group(2)]


def field(name: str, text: str) -> str:
    """Reads one top level string of the JSON result, empty when it is missing or no JSON."""
    try:
        value = json.loads(text)
    except ValueError:
        return ""
    found = value.get(name) if isinstance(value, dict) else None
    return found if isinstance(found, str) else ""


def xcrun(*args: str, capture: bool = False) -> subprocess.CompletedProcess:
    return app_bundle.run_tool(
        ["xcrun", *args], stdout=subprocess.PIPE if capture else None, text=True, check=False
    )


def check_inputs(zip_file: str, app: str) -> tuple[str, int, int]:
    """Returns the id to resume ("" for a new upload), the limit and the interval in seconds."""
    for name in REQUIRED:
        # Names only. The value is never printed.
        if not os.environ.get(name):
            raise Failure(f"{name} is empty: notarization needs it")
    resume = os.environ.get("NOTARY_SUBMISSION_ID", "")
    if resume:
        if UUID.fullmatch(resume) is None:
            raise Failure("NOTARY_SUBMISSION_ID is not a UUID")
    elif not Path(zip_file).is_file():
        raise Failure(f"no zip at {zip_file}")
    if not (Path(app) / "Contents").is_dir():
        raise Failure(f"not an app bundle: {app}")
    limit = seconds(os.environ.get("NOTARY_TIMEOUT") or "45m", "NOTARY_TIMEOUT")
    interval = seconds(os.environ.get("NOTARY_POLL_INTERVAL") or "30", "NOTARY_POLL_INTERVAL")
    if interval < 1:
        raise Failure("NOTARY_POLL_INTERVAL must be at least 1")
    return resume, limit, interval


def write_key(work: Path) -> Path:
    key = work / "AuthKey.p8"
    try:
        decoded = base64.b64decode(
            "".join(os.environ["APPLE_NOTARY_KEY_P8_BASE64"].split()), validate=True
        )
    except (binascii.Error, ValueError) as error:
        raise Failure("APPLE_NOTARY_KEY_P8_BASE64 is not valid base64") from error
    descriptor = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(decoded)
    if b"-----BEGIN PRIVATE KEY-----" not in decoded:
        raise Failure("APPLE_NOTARY_KEY_P8_BASE64 does not decode to a .p8 private key")
    return key


def poll(submission: str, auth: list[str], limit: int, interval: int) -> tuple[str, str]:
    """Polls until the status is final. Returns the last JSON result and the status."""
    # A failed poll (network, service) is retried. Five in a row stop the run, so an auth error
    # does not wait out the whole limit.
    elapsed = 0
    errors = 0
    while True:
        info = xcrun(
            "notarytool", "info", submission, *auth, "--output-format", "json", capture=True
        )
        if info.returncode == 0:
            errors = 0
            result = info.stdout.rstrip("\n")
            state = field("status", result)
            print(f"submission {submission}: {state or 'no status'}")
            if state and state != "In Progress":
                return result, state
        else:
            errors += 1
            print(
                f"could not read the status of {submission} "
                f"(notarytool exit {info.returncode}, {errors} in a row)",
                file=sys.stderr,
            )
            if errors >= MAX_POLL_ERRORS:
                raise Failure(
                    f"giving up on submission {submission}, it may still be processing: "
                    f"rerun with NOTARY_SUBMISSION_ID={submission}"
                )
        if elapsed >= limit:
            print(
                f"timed out after {limit}s: submission {submission} may still be processing.",
                file=sys.stderr,
            )
            print(
                f"Continue it with NOTARY_SUBMISSION_ID={submission}. "
                "The ticket only fits an app with the same signed code.",
                file=sys.stderr,
            )
            raise Failure("")
        app_bundle.run_tool(["sleep", str(interval)], check=False)
        elapsed += interval


def notarize(zip_file: str, app: str) -> None:
    resume, limit, interval = check_inputs(zip_file, app)
    base = (os.environ.get("RUNNER_TEMP") or os.environ.get("TMPDIR") or "/tmp").removesuffix("/")
    os.umask(0o077)
    work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=base))
    try:
        key = write_key(work)
        auth = [
            "--key",
            str(key),
            "--key-id",
            os.environ["APPLE_NOTARY_KEY_ID"],
            "--issuer",
            os.environ["APPLE_NOTARY_ISSUER_ID"],
        ]

        if resume:
            submission = resume
            print(f"continuing submission {submission}, nothing is uploaded")
        else:
            print(f"submitting {zip_file}")
            upload = xcrun(
                "notarytool", "submit", zip_file, *auth, "--output-format", "json", capture=True
            )
            if upload.returncode != 0:
                raise Failure("the upload failed")
            print(upload.stdout.rstrip("\n"))
            submission = field("id", upload.stdout)
            if not submission:
                raise Failure("the upload gave no submission id")
            print(f"submission id {submission}")

        result, state = poll(submission, auth, limit, interval)
        print(result)
        if state != "Accepted":
            print(f"notarization failed: status '{state}'", file=sys.stderr)
            if xcrun("notarytool", "log", submission, *auth).returncode != 0:
                print(f"could not fetch the notary log of {submission}", file=sys.stderr)
            raise Failure("")

        for step in ("staple", "validate"):
            stapler = xcrun("stapler", step, app)
            if stapler.returncode != 0:
                raise Failure("", stapler.returncode)
        print(f"notarized and stapled {app} (submission {submission})")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def exit_on_signal(number: int, frame: object) -> None:
    """Turns SIGTERM and SIGHUP into an exit, so the finally block removes the key files."""
    raise SystemExit(128 + number)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: notarize.py <zip> <path to .app>", file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, exit_on_signal)
    signal.signal(signal.SIGHUP, exit_on_signal)
    try:
        notarize(args[0], args[1].removesuffix("/"))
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
