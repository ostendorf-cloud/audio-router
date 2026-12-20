# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Fake command line tools for the tests of the scripts.

A fake is a small Python file with a shebang for the running interpreter. It sits in a temporary
directory that comes first on PATH, logs its calls to the file in CALL_LOG and then runs the body
the test gave it. The scripts run as subprocesses, so a test sees what the child tools print too.

A body can use these names: os, sys, ARGS (the arguments), NAME (the tool), log(text) (one line
in the call log) and log_call() (the line "<name> <arguments>").
"""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]

PRELUDE = """\
import os
import sys

NAME = {name!r}
ARGS = sys.argv[1:]


def log(text):
    with open(os.environ["CALL_LOG"], "a", encoding="utf-8") as handle:
        handle.write(text + "\\n")


def log_call():
    log(" ".join([NAME, *ARGS]))


"""

# Variables the scripts read. A test starts without them, so the environment of the machine that
# runs the tests cannot change a result.
SCRUBBED = (
    "ALLOW_DOWNGRADE",
    "APPLE_CERT_P12_BASE64",
    "APPLE_CERT_PASSWORD",
    "APPLE_NOTARY_ISSUER_ID",
    "APPLE_NOTARY_KEY_P8_BASE64",
    "APPLE_NOTARY_KEY_ID",
    "AUDIT_TAP",
    "CASK_PATH",
    "GH_TOKEN",
    "GITHUB_ACTIONS",
    "NOTARY_POLL_INTERVAL",
    "NOTARY_SUBMISSION_ID",
    "NOTARY_TIMEOUT",
    "RELEASE_TAG",
    "RUNNER_TEMP",
    "SIGNING_IDENTITY",
    "SIGNING_KEYCHAIN",
    "SIGNING_REQUIRED",
    "TAG",
    "TAP_BRANCH",
    "TAP_REPOSITORY",
    "TAP_TOKEN",
    "VERIFY_MODE",
    "VERIFY_SIGNATURE",
    "VERSION",
    "ZIP_SHA256",
)


@dataclass
class Result:
    code: int
    stdout: str
    stderr: str
    calls: list[str]

    @property
    def output(self) -> str:
        return self.stdout + self.stderr


def install(directory: Path, name: str, body: str = "log_call()\n") -> Path:
    """Writes the fake tool name into directory and returns its path."""
    path = directory / name
    source = f"#!{sys.executable}\n" + PRELUDE.format(name=name) + textwrap.dedent(body)
    path.write_text(source, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def build_environment(
    fake_directory: Path | None,
    call_log: Path,
    env: dict[str, str] | None = None,
) -> dict[str, str]:
    """Returns the environment of a run: no variable of the scripts, the fakes first on PATH."""
    environment = {key: value for key, value in os.environ.items() if key not in SCRUBBED}
    if fake_directory is not None:
        environment["PATH"] = str(fake_directory) + os.pathsep + environment.get("PATH", "")
    environment["CALL_LOG"] = str(call_log)
    environment.update(env or {})
    return environment


def run_script(
    script: str,
    args: list[str] | tuple[str, ...] = (),
    *,
    fake_directory: Path | None = None,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    call_log: Path | None = None,
) -> Result:
    """Runs scripts/<script> as a subprocess and returns its code, output and the call log."""
    with tempfile.TemporaryDirectory(prefix="fake-tools-log.") as scratch:
        log = call_log if call_log is not None else Path(scratch) / "calls"
        log.touch()
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *args],
            env=build_environment(fake_directory, log, env),
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        calls = log.read_text(encoding="utf-8").splitlines()
    return Result(completed.returncode, completed.stdout, completed.stderr, calls)


# A codesign that accepts any app as an ad hoc build with the hardened runtime and no entitlements,
# shaped after the measured output of the real tool. FAKE_VERIFY_STATUS makes `--verify` fail.
CODESIGN_AD_HOC = """\
log_call()
if ARGS[0] == "--verify":
    sys.exit(int(os.environ.get("FAKE_VERIFY_STATUS", "0")))
if ARGS[0] == "-dvv":
    sys.stderr.write(
        "CodeDirectory v=20500 size=1234 flags=0x10002(adhoc,runtime) hashes=30+7\\n"
        "Signature=adhoc\\n"
    )
    sys.exit(0)
if ARGS[0] == "-d":
    sys.stdout.write('<?xml version="1.0"?><plist version="1.0"><dict></dict></plist>')
    sys.exit(0)
sys.exit(64)
"""
