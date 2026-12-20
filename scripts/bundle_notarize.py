# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Notarizes the zip of dist/audio-router.app and staples the ticket to the app.

Usage:
    python scripts/bundle_notarize.py

This is `task bundle:notarize`. It reads ARFullVersion from dist/audio-router.app and runs
notarize.py on dist/audio-router-<version>-arm64.zip and the app. The environment and the exit
codes are those of notarize.py. Run `task bundle:zip` again afterwards: the zip that was submitted
does not carry the ticket.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

import app_bundle
import notarize


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        print("usage: bundle_notarize.py", file=sys.stderr)
        return 2
    try:
        version = app_bundle.full_version()
    except (OSError, KeyError) as error:
        print(f"cannot read ARFullVersion of {app_bundle.APP}: {error}", file=sys.stderr)
        return 1
    return notarize.main([str(app_bundle.zip_path(version)), str(app_bundle.APP)])


if __name__ == "__main__":
    # Child tools write to the same stream, so keep the order of the lines in a CI log.
    sys.stdout.reconfigure(line_buffering=True)
    sys.exit(main())
