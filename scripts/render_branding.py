# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Renders the SVG sources in Resources/Branding to PNGs and writes them into the repository.

Usage:
    python scripts/render_branding.py

It writes:
    Resources/AppIcon.iconset/icon_*.png             app icon, 16 to 512 pt at 1x and 2x
    Resources/Branding/menubar-<state>.png, @2x.png  menu bar template images, 16 pt at 1x and 2x
    Resources/Branding/preview.png                   contact sheet of both for review

Needs swiftc and AppKit from the macOS SDK, nothing else. NSImage reads SVG through CoreSVG. The
renderer is scripts/render-branding.swift, which this script compiles into a temporary folder.

Exit codes: 0 rendered, 1 a failing tool (its own code), 2 wrong usage.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "Resources" / "Branding"
ICONSET = ROOT / "Resources" / "AppIcon.iconset"
STATES = ("off", "running", "warning", "error")
ICON_SIZES = (16, 32, 128, 256, 512)


def render_all(work: Path) -> None:
    modules = work / "module-cache"
    os.environ["CLANG_MODULE_CACHE_PATH"] = str(modules)
    renderer = work / "render"
    app_bundle.run_tool(
        [
            "swiftc",
            "-O",
            "-module-cache-path",
            str(modules),
            str(ROOT / "scripts" / "render-branding.swift"),
            "-o",
            str(renderer),
        ],
        check=True,
    )

    def render(source: Path, size: int, target: Path) -> None:
        app_bundle.run_tool(
            [str(renderer), "render", str(source), str(size), str(target)], check=True
        )

    for state in STATES:
        svg = BRANDING / f"menubar-{state}.svg"
        render(svg, 16, BRANDING / f"menubar-{state}.png")
        render(svg, 32, BRANDING / f"menubar-{state}@2x.png")

    for size in ICON_SIZES:
        svg = BRANDING / "app-icon.svg"
        render(svg, size, ICONSET / f"icon_{size}x{size}.png")
        render(svg, size * 2, ICONSET / f"icon_{size}x{size}@2x.png")

    app_bundle.run_tool(
        [str(renderer), "sheet", str(BRANDING), str(ICONSET), str(BRANDING / "preview.png")],
        check=True,
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        print("usage: render_branding.py", file=sys.stderr)
        return 2
    work = Path(tempfile.mkdtemp(prefix="render-branding."))
    try:
        render_all(work)
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    except OSError as error:
        print(f"{error.filename or ''}: {error.strerror or error}".lstrip(": "), file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"rendered {BRANDING} and {ICONSET}")
    return 0


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
