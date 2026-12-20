# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Pushes the Homebrew cask for the release TAG to the organization's tap.

Usage:
    python scripts/publish_homebrew_cask.py

Modeled on gitcd's scripts/publish-homebrew-formula.sh.

Order, and why it is safe to run again:
  1. the release must be published, so the cask's URL resolves, and must not be a pre-release, by
     the release's own flags;
  2. the zip and its .sha256 file are downloaded from the release;
  3. the hash of the downloaded zip is verified, see VERIFY_MODE;
  4. the cask is rendered from the version and that hash by render_cask.py, and its version and
     sha256 lines are checked against both;
  5. the tap's current file is compared: an identical one is left alone, a newer version in the tap
     is refused, otherwise one commit is made through the contents API.
A rerun for the same tag finds the identical file and changes nothing.

Environment:
    TAG             the release tag, such as v0.1.0 (required)
    TAP_TOKEN       token that writes the tap only (required)
    GH_TOKEN        token that reads this repository's release
    TAP_REPOSITORY  default ostendorf-cloud/homebrew-tap
    TAP_BRANCH      default main
    CASK_PATH       default Casks/audio-router.rb
    ALLOW_DOWNGRADE true lets a tag older than the tap's cask through
    ZIP_SHA256      the hash an earlier job of the same run recorded, see VERIFY_MODE
    VERIFY_MODE     what the downloaded zip is verified against:
      hash      (default) ZIP_SHA256, a hash an earlier job of the same run recorded, and the
                release's .sha256 file. On a release event it is the hash the bundle job computed
                before it uploaded the zip. On a manual cask-tag run it is the hash the
                verify-asset job computed on the zip it verified. Rests on the integrity of the
                workflow run's own outputs. The workflow uses this mode on both paths.
      checksums the release's .sha256 file only. No workflow calls it. It proves the cask agrees
                with the published assets, not that they are the ones the build produced or the
                ones a check verified.

Neither token is ever printed.

Exit codes: 0 pushed, up to date or a pre-release skipped, 1 any refusal or failure, 2 a tag whose
version render_cask.py refuses, such as v01.0.0.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import app_bundle
import render_cask

TAG_PATTERN = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+([-+][0-9A-Za-z.+-]+)?")
PLAIN_TAG_PATTERN = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
VERSION_LINE = re.compile(r'^  version "([^"]*)"$', re.MULTILINE)
JQ_FLAGS = '"\\(.isDraft) \\(.isPrerelease)"'


class Failure(Exception):
    """A refusal. The message goes to stderr and the exit code is code."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def version_key(version: str) -> tuple[tuple[int, int, str], ...]:
    """Orders versions by number, like sort -V: 1.0.10 is newer than 1.0.9."""
    parts = re.findall(r"[0-9]+|[^0-9]+", version)
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts)


def gh(*args: str, token: str | None = None, **options) -> subprocess.CompletedProcess:
    """Runs gh. token replaces GH_TOKEN for this call only."""
    env = dict(os.environ)
    if token is not None:
        env["GH_TOKEN"] = token
    return app_bundle.run_tool(["gh", *args], env=env, check=False, **options)


def release_flags(tag: str) -> tuple[str, str]:
    # The release's own flags decide, not the tag's spelling.
    view = gh(
        "release",
        "view",
        tag,
        "--json",
        "isDraft,isPrerelease",
        "--jq",
        JQ_FLAGS,
        stdout=subprocess.PIPE,
        text=True,
    )
    fields = view.stdout.split()
    if view.returncode != 0 or len(fields) < 2:
        raise Failure(
            f"cannot read the release for {tag}: "
            "it is missing, still a draft or not visible to the token"
        )
    return fields[0], fields[1]


def download(tag: str, version: str, directory: Path) -> tuple[Path, Path]:
    zip_name = f"audio-router-{version}-arm64.zip"
    for asset in (zip_name, f"{zip_name}.sha256"):
        result = gh(
            "release", "download", tag, "--pattern", asset, "--dir", str(directory), "--clobber"
        )
        if result.returncode != 0:
            raise Failure(f"cannot download {asset} from the release {tag}")
    return directory / zip_name, directory / f"{zip_name}.sha256"


def verify_downloads(tag: str, zip_file: Path, sums_file: Path, verify_mode: str) -> str:
    """Returns the zip hash once it matched the .sha256 file and, in hash mode, ZIP_SHA256."""
    got = hashlib.sha256(zip_file.read_bytes()).hexdigest()
    # The .sha256 file is one "<hash>  <name>" line, as app-release.yaml writes it.
    lines = sums_file.read_text(encoding="utf-8", errors="replace").splitlines()
    fields = lines[0].split(None, 1) if lines else []
    listed_hash = fields[0] if fields else ""
    listed_name = fields[1].strip() if len(fields) > 1 else ""
    if listed_name != zip_file.name or listed_hash != got:
        raise Failure(
            f"{zip_file.name} of {tag} does not match the release's "
            f"{zip_file.name}.sha256, nothing pushed"
        )
    if verify_mode == "hash":
        recorded = os.environ.get("ZIP_SHA256", "")
        if not recorded:
            raise Failure(
                f"no zip hash recorded for {tag} by the bundle job "
                "or the verify-asset job of this run"
            )
        if got != recorded:
            raise Failure(
                f"{zip_file.name} of {tag} differs from the zip hash recorded by the bundle job "
                "or the verify-asset job, nothing pushed"
            )
    return got


def publish(tag: str, work_dir: Path) -> int:
    tap_token = os.environ["TAP_TOKEN"]
    tap_repository = os.environ.get("TAP_REPOSITORY") or "ostendorf-cloud/homebrew-tap"
    tap_branch = os.environ.get("TAP_BRANCH") or "main"
    cask_path = os.environ.get("CASK_PATH") or "Casks/audio-router.rb"
    verify_mode = os.environ.get("VERIFY_MODE") or "hash"
    allow_downgrade = os.environ.get("ALLOW_DOWNGRADE") or "false"

    if verify_mode not in ("hash", "checksums"):
        raise Failure(f"unknown VERIFY_MODE {verify_mode}, want hash or checksums")
    if TAG_PATTERN.fullmatch(tag) is None:
        raise Failure(f"{tag} is not a release tag of the form vMAJOR.MINOR.PATCH")

    draft, prerelease = release_flags(tag)
    if draft != "false":
        raise Failure(f"{tag} is a draft, the cask's URL would not resolve")
    if prerelease == "true":
        print(f"{tag} is a pre-release, no cask pushed")
        return 0
    if PLAIN_TAG_PATTERN.fullmatch(tag) is None:
        raise Failure(f"{tag} is not a plain vMAJOR.MINOR.PATCH tag, nothing pushed")

    version = tag.removeprefix("v")
    download_dir = work_dir / "release"
    download_dir.mkdir()
    zip_file, sums_file = download(tag, version, download_dir)
    got = verify_downloads(tag, zip_file, sums_file, verify_mode)

    try:
        cask_text = render_cask.render(version, got)
    except ValueError as error:
        raise Failure(str(error), 2) from error
    # States for the reader what the cask must carry before it leaves this job.
    cask_lines = cask_text.splitlines()
    if f'  version "{version}"' not in cask_lines or f'  sha256 "{got}"' not in cask_lines:
        raise Failure(
            f"the rendered cask does not carry version {version} "
            f"and the hash of {zip_file.name}, nothing pushed"
        )
    cask = cask_text.encode("utf-8")

    endpoint = f"repos/{tap_repository}/contents/{cask_path}"
    read_error = f"cannot read {cask_path} from {tap_repository}"

    # Read the current file first. Only a 404 means "no cask yet", any other failure (token, 5xx,
    # rate limit) stops here instead of being mistaken for a missing file.
    sha = ""
    lookup = gh(
        "api",
        f"{endpoint}?ref={tap_branch}",
        "--jq",
        ".sha",
        token=tap_token,
        capture_output=True,
        text=True,
    )
    if lookup.returncode == 0:
        sha = lookup.stdout.rstrip("\n")
        raw = gh(
            "api",
            "-H",
            "Accept: application/vnd.github.raw+json",
            f"{endpoint}?ref={tap_branch}",
            token=tap_token,
            stdout=subprocess.PIPE,
        )
        if raw.returncode != 0:
            raise Failure(read_error)
        if raw.stdout == cask:
            print(f"{cask_path} in {tap_repository} is already up to date for {tag}")
            return 0
        # Never put an older cask over a newer one. Only the manual run can override this, with
        # its explicit input. Only plain MAJOR.MINOR.PATCH versions reach this point.
        found = VERSION_LINE.search(raw.stdout.decode("utf-8", errors="replace"))
        tap_version = found.group(1) if found else ""
        if not tap_version:
            raise Failure(f"cannot read the version of {cask_path} in {tap_repository}")
        if (
            tap_version != version
            and version_key(tap_version) > version_key(version)
            and allow_downgrade != "true"
        ):
            raise Failure(
                f"the tap holds {tap_version}, newer than {version}: "
                "refusing to put an older cask back"
            )
    elif "HTTP 404" not in lookup.stderr:
        raise Failure(read_error)

    print(f"pushing {cask_path} for {tag} to {tap_repository}")
    put_args = [
        "api",
        "-X",
        "PUT",
        endpoint,
        "-f",
        f"message=audio-router {version}",
        "-f",
        f"branch={tap_branch}",
        "-f",
        f"content={base64.b64encode(cask).decode('ascii')}",
    ]
    if sha:
        put_args += ["-f", f"sha={sha}"]
    if gh(*put_args, "--silent", token=tap_token).returncode != 0:
        raise Failure(
            f"cannot push {cask_path} for {tag} to {tap_repository}: "
            "the release is public without a cask, use the manual run with the tag"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    del argv
    tag = os.environ.get("TAG", "")
    if not tag:
        print("TAG is required", file=sys.stderr)
        return 1
    if not os.environ.get("TAP_TOKEN"):
        print("TAP_TOKEN is required", file=sys.stderr)
        return 1
    work_dir = Path(tempfile.mkdtemp(prefix="publish-homebrew-cask."))
    try:
        return publish(tag, work_dir)
    except Failure as failure:
        print(failure, file=sys.stderr)
        return failure.code
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
