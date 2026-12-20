# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Builds dist/audio-router.app: arm64 release build, Info.plist, icon, menu bar images, signature.

Usage:
    python scripts/bundle.py             build and sign
    python scripts/bundle.py --dry-run   print the rendered Info.plist and stop

Signs with the Developer ID identity in $SIGNING_IDENTITY when it is set, ad hoc otherwise
(sign_app.py). Needs the Swift toolchain and the macOS tools codesign, iconutil and plutil. No
Xcode.

The version comes from $VERSION, else from `git describe --tags --always`, else 0.0.0-dev. It must
be MAJOR.MINOR.PATCH with an optional -suffix or +build, at most 64 characters.

Exit codes: 0 built (or printed), 1 a bad version or a failing step, 2 wrong usage.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import app_bundle
import sign_app

ROOT = Path(__file__).resolve().parents[1]
NUMBER = "(0|[1-9][0-9]*)"
VERSION_PATTERN = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}([-+][0-9A-Za-z][0-9A-Za-z.-]*)?")
MAX_VERSION_LENGTH = 64
STATES = ("off", "running", "warning", "error")


def choose_version(given: str, described: str) -> str:
    """Returns the version before validation.

    given is $VERSION, described is the output of `git describe --tags --always` (empty when git
    printed nothing). A given version loses a leading v. A described one is used when it is a
    version, else it is kept as 0.0.0-dev-<described>.
    """
    if given:
        return given.removeprefix("v")
    version = described.removeprefix("v")
    if not version:
        return "0.0.0-dev"
    if VERSION_PATTERN.fullmatch(version) is None:
        # git describe printed a commit hash or a tag that is not MAJOR.MINOR.PATCH.
        return f"0.0.0-dev-{version}"
    return version


def check_version(version: str) -> None:
    """Raises ValueError for a version the bundle must not carry."""
    if (
        len(version) > MAX_VERSION_LENGTH
        or "--" in version
        or VERSION_PATTERN.fullmatch(version) is None
    ):
        raise ValueError(
            f"invalid version '{version}', expected MAJOR.MINOR.PATCH[-suffix], "
            f"no '--', at most {MAX_VERSION_LENGTH} characters"
        )


def numeric_core(version: str) -> str:
    """Returns the version before the first - or +."""
    return re.split(r"[-+]", version, maxsplit=1)[0]


def render_plist(template: str, version: str) -> str:
    """Returns the Info.plist text. Apple allows only digits and periods in
    CFBundleShortVersionString and CFBundleVersion. Both get the numeric core, so 0.1.0-rc.2 and
    0.1.0 carry the same value there and the order of an rc below the stable release is not
    expressed. The full version goes into the custom key ARFullVersion."""
    text = template.rstrip("\n")
    text = text.replace("@VERSION@", numeric_core(version))
    return text.replace("@FULL_VERSION@", version) + "\n"


def git_describe() -> str:
    result = app_bundle.run_tool(
        ["git", "describe", "--tags", "--always"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    return result.stdout.rstrip("\n") if result.returncode == 0 else ""


def run(*args: str) -> str:
    """Runs a tool and returns its stdout. A failing tool raises CalledProcessError."""
    return app_bundle.run_tool(args, stdout=subprocess.PIPE, text=True, check=True).stdout


def build(plist: str, version: str) -> int:
    # Build first. A failed build leaves the previous bundle alone.
    # Only the app product is built, so audio-router-proto never enters the bundle.
    run_inherit = (
        "swift",
        "build",
        "-c",
        "release",
        "--arch",
        "arm64",
        "--product",
        "AudioRouterApp",
    )
    app_bundle.run_tool(run_inherit, check=True)
    bin_dir = run("swift", "build", "-c", "release", "--arch", "arm64", "--show-bin-path").rstrip(
        "\n"
    )

    app = ROOT / "dist" / "audio-router.app"
    ok = False
    try:
        shutil.rmtree(app, ignore_errors=True)
        (app / "Contents" / "MacOS").mkdir(parents=True)
        (app / "Contents" / "Resources").mkdir(parents=True)
        shutil.copy(Path(bin_dir) / "AudioRouterApp", app / "Contents" / "MacOS" / "audio-router")

        (app / "Contents" / "Info.plist").write_text(plist, encoding="utf-8")
        app_bundle.run_tool(["plutil", "-lint", str(app / "Contents" / "Info.plist")], check=True)

        app_bundle.run_tool(
            [
                "iconutil",
                "-c",
                "icns",
                str(ROOT / "Resources" / "AppIcon.iconset"),
                "-o",
                str(app / "Contents" / "Resources" / "AppIcon.icns"),
            ],
            check=True,
        )

        # Menu bar template images, one per ShellStatus at 1x and 2x. The app loads them with
        # Bundle.main.image(forResource:). That is the plain app bundle layout and does not depend
        # on the resource bundle and accessor that SwiftPM generates for target resources.
        for state in STATES:
            for name in (f"menubar-{state}.png", f"menubar-{state}@2x.png"):
                shutil.copy(ROOT / "Resources" / "Branding" / name, app / "Contents" / "Resources")

        # Hardened runtime, Resources/AudioRouter.entitlements (no sandbox). Developer ID when
        # SIGNING_IDENTITY is set, ad hoc otherwise. See sign_app.py for SIGNING_KEYCHAIN and
        # SIGNING_REQUIRED.
        code = sign_app.main([str(app)])
        if code != 0:
            return code
        ok = True
    finally:
        if not ok:
            shutil.rmtree(app, ignore_errors=True)
    print(f"built {app} (version {version})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args not in ([], ["--dry-run"]):
        print("usage: bundle.py [--dry-run]", file=sys.stderr)
        return 2
    dry_run = bool(args)

    os.chdir(ROOT)
    given = os.environ.get("VERSION", "")
    version = choose_version(given, "" if given else git_describe())
    try:
        check_version(version)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    template = (ROOT / "Resources" / "Info.plist.template").read_text(encoding="utf-8")
    plist = render_plist(template, version)

    if dry_run:
        print(plist, end="")
        return 0
    try:
        return build(plist, version)
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    except OSError as error:
        print(f"{error.filename or ''}: {error.strerror or error}".lstrip(": "), file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
