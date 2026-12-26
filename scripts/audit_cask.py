# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Runs `brew audit --cask --strict` and `brew style --cask` on a rendered cask.

Usage:
    python scripts/audit_cask.py <cask file>

It works the way gitcd's scripts/audit-formula.sh does for its formula: the cask is committed into
a scratch git repository, that repository is tapped under its own name, the one cask is trusted,
both commands run on it, and trust and tap are removed at the end, on every exit path. It refuses
to run when the scratch tap name is already tapped, so it never touches a tap that was there
before.

No --online: the audit does not download the zip, so it checks neither the hash nor the signature.
It says nothing about the ad hoc signature or about Gatekeeper.

CI only: it needs Homebrew, which the macOS runner carries. It executes nothing of the cask, but
brew loads it as Ruby on this machine. Run it locally only on a machine where a scratch tap is
acceptable.

Environment:
    AUDIT_TAP   name of the scratch tap, default audio-router-ci/audit

Exit codes: 0 both commands passed, 1 the audit or the style check failed, the code of brew when
a listing, tap or trust failed, 2 wrong usage, a missing cask, no brew or a scratch tap that is
already tapped.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle

NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9@._+-]*")
BREW_ENVIRONMENT = {
    "HOMEBREW_NO_AUTO_UPDATE": "1",
    "HOMEBREW_NO_ANALYTICS": "1",
    "HOMEBREW_NO_ENV_HINTS": "1",
    "HOMEBREW_NO_INSTALL_CLEANUP": "1",
}


def die(message: str) -> int:
    print(f"audit-cask: {message}", file=sys.stderr)
    return 2


def brew_quiet(*args: str) -> None:
    """Runs brew and ignores its output and its status. Used for cleanup only."""
    app_bundle.run_tool(
        ["brew", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
    )


def git(work: Path, *args: str) -> None:
    app_bundle.run_tool(["git", "-C", str(work), *args], check=True)


def audit(cask: Path, tap: str, name: str) -> int:
    ref = f"{tap}/{name}"
    work: Path | None = None
    tapped = False
    trusted = False
    try:
        # The list is read first and searched as a variable, so a pipe cannot end by SIGPIPE and
        # read as "not tapped". A failing listing stops the run.
        listing = app_bundle.run_tool(["brew", "tap"], capture_output=True, text=True, check=False)
        if listing.returncode != 0:
            return listing.returncode
        if tap in listing.stdout.splitlines():
            return die(
                f"{tap} is already tapped: untap it first, this check needs its own scratch tap"
            )

        work = Path(tempfile.mkdtemp(prefix="audit-cask."))
        (work / "Casks").mkdir()
        shutil.copyfile(cask, work / "Casks" / f"{name}.rb")
        git(work, "init", "--quiet")
        git(work, "add", "Casks")
        git(
            work,
            "-c",
            "user.name=ci",
            "-c",
            "user.email=ci@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--quiet",
            "-m",
            "cask under audit",
        )

        tap_code = app_bundle.run_tool(["brew", "tap", tap, str(work)], check=False).returncode
        if tap_code != 0:
            return tap_code
        tapped = True

        # brew audit and brew style refuse to load a cask from an untrusted tap. The narrow form
        # trusts this one cask only.
        trusted = True
        trust_code = app_bundle.run_tool(["brew", "trust", "--cask", ref], check=False).returncode
        if trust_code != 0:
            return trust_code

        status = 0
        if (
            app_bundle.run_tool(
                ["brew", "audit", "--cask", "--strict", ref], check=False
            ).returncode
            != 0
        ):
            status = 1
        if app_bundle.run_tool(["brew", "style", "--cask", ref], check=False).returncode != 0:
            status = 1
        return status
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    finally:
        # Trust is stored outside the tap, so untapping is not assumed to drop it.
        if trusted:
            brew_quiet("untrust", "--cask", ref)
        if tapped:
            brew_quiet("untap", "--force", tap)
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: audit_cask.py <cask file>", file=sys.stderr)
        return 2
    cask = Path(args[0])
    tap = os.environ.get("AUDIT_TAP") or "audio-router-ci/audit"
    name = cask.name.removesuffix(".rb")

    if not cask.is_file() or cask.stat().st_size == 0:
        return die(f"{cask} is missing or empty")
    if NAME_PATTERN.fullmatch(name) is None:
        return die(f"unexpected cask name '{name}'")
    if shutil.which("brew") is None:
        return die("brew not found: this check needs Homebrew on the runner")
    os.environ.update(BREW_ENVIRONMENT)
    return audit(cask, tap, name)


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
