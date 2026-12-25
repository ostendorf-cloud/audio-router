# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""The publish steps of the landing image of a release.

The workflow `landing-release` calls these steps through the tasks `release:landing-verify`,
`release:landing-image-platform` and `release:landing-image-manifest`. `image` is the local build
of both platforms and pushes nothing.

An image is published in two steps. `image-platform` builds one platform on a runner of that
platform and pushes it by digest, without a tag. It writes the digest to `dist/digests`.
`image-manifest` creates the index from the digests of all platforms, gives it the version as its
only tag and signs it keylessly with cosign.

The tag comes from RELEASE_TAG, for example `v1.2.3`. The registry owner comes from REPO_OWNER and
is written in lower case. The revision is the full commit hash of the checkout. The index gets one
tag, the version. No tag moves.

A step completes what is missing and never overwrites: a version that is already in the registry
is not built again, and its index is only signed if it has no signature by this workflow.

The steps `verify`, `image-platform` and `image-manifest` run only in the workflow `landing-release`
of GitHub Actions (GITHUB_ACTIONS=true, GITHUB_WORKFLOW=landing-release). `image` refuses any push.

Usage:
    python scripts/release_image.py verify
    python scripts/release_image.py image
    python scripts/release_image.py image-platform linux/amd64|linux/arm64
    python scripts/release_image.py image-manifest

Environment: RELEASE_TAG (`image`: v0.0.0-dev when empty), REPO_OWNER (`image`: ostendorf-cloud
when empty), GITHUB_REPOSITORY (image-manifest), GH_TOKEN (package lookup).
Exit codes: 0 on success, 1 on a refused or failed step, 2 on a wrong command line.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

REGISTRY = "ghcr.io"
IMAGE = "audio-router-landing"
CONTAINERFILE = "build/landing/Containerfile"
PLATFORMS = ("linux/amd64", "linux/arm64")
DIGEST_DIR = Path(__file__).resolve().parent.parent / "dist" / "digests"
WORKFLOW = "landing-release"
OIDC_ISSUER = "https://token.actions.githubusercontent.com"
DEV_TAG = "v0.0.0-dev"
# The owner of the local build when REPO_OWNER is empty. The build pushes nothing.
DEV_OWNER = "ostendorf-cloud"
# The scanner of the build writes one SBOM attestation per platform into the image index. The
# signature of the index covers them. The scanner is pinned like every other image.
SBOM_SCANNER = (
    "docker/buildkit-syft-scanner:1.9.0@sha256:"
    "e930c2697be77cb7271d316ecfa78768b5eac73de3b16018ed38eb0ea0b5a7cb"
)
TAG_PATTERN = re.compile(r"v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)")
DIGEST_PATTERN = re.compile(r"sha256:[0-9a-f]{64}\b")
# What a registry or a tool says about something that is not there. Any other error stops the run.
# buildx prints the reference with its tag before "not found", gh prints "HTTP 404". A bare
# "not found" or 404 is not enough: a missing program or the tag 1.2.404 would match.
NOT_FOUND = re.compile(
    rf"{re.escape(REGISTRY)}/[\w./-]+:[\w.-]+: not found"
    r"|manifest unknown|name unknown|no such manifest|\bHTTP 404\b",
    re.I,
)
# ghcr answers like this for a package that does not exist yet, and for one it refuses.
DENIED = re.compile(r"\bdenied\b|\bunauthorized\b|\b40[13]\b", re.I)
NO_SIGNATURE = re.compile(r"no signatures found|no matching signatures", re.I)

Runner = Callable[[Sequence[str], Mapping[str, str] | None, str | None], str]


class Missing(Exception):
    """A lookup found nothing."""


def version_from_tag(tag: str) -> str:
    """Returns the version of a release tag, without the v. Refuses anything else."""
    match = TAG_PATTERN.fullmatch(tag)
    if not match:
        raise ValueError(f"{tag!r} is not a release tag like v1.2.3")
    return match.group(1)


def registry_path(owner: str, *parts: str) -> str:
    """The lower case registry path below an owner."""
    if not owner:
        raise ValueError("the registry owner is empty")
    return "/".join([REGISTRY, owner, *parts]).lower()


def require_workflow(env: Mapping[str, str]) -> None:
    """Publishing happens in the workflow of GitHub Actions that this step names, nowhere else."""
    if env.get("GITHUB_ACTIONS") != "true" or env.get("GITHUB_WORKFLOW") != WORKFLOW:
        raise ValueError(f"this step runs only in the workflow {WORKFLOW!r} of GitHub Actions")


def signer_pattern(repository: str) -> str:
    """The identity pattern of a signature made by this workflow. A release event runs on the tag
    ref, a manual repeat on main."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError(f"{repository!r} is not a repository like owner/name")
    escaped = re.escape(repository)
    workflow = re.escape(f"/.github/workflows/{WORKFLOW}.yaml")
    return rf"^https://github\.com/{escaped}{workflow}@refs/(heads/main|tags/v[0-9][^/]*)$"


def digest_file(platform: str, directory: Path = DIGEST_DIR) -> Path:
    """The file that holds the digest of one platform, like `landing-arm64`."""
    if platform not in PLATFORMS:
        raise ValueError(f"{platform!r} is not one of {', '.join(PLATFORMS)}")
    return directory / f"landing-{platform.split('/')[1]}"


def build_command(version: str, revision: str, owner: str, created: str) -> list[str]:
    """The local build of both platforms. It pushes nothing."""
    return [
        "docker", "buildx", "build",
        "--platform", ",".join(PLATFORMS),
        "--file", CONTAINERFILE,
        "--build-arg", f"VERSION={version}",
        "--build-arg", f"REVISION={revision}",
        "--label", f"org.opencontainers.image.created={created}",
        "--tag", f"{registry_path(owner, IMAGE)}:{version}",
        ".",
    ]  # fmt: skip


def platform_command(
    platform: str, version: str, revision: str, owner: str, created: str, metadata_file: str
) -> list[str]:
    """The build of one platform. It pushes the image by digest, without a tag, with SBOM and
    provenance. The index that carries the tag is made by `manifest_command`."""
    reference = registry_path(owner, IMAGE)
    output = f"type=image,name={reference},push-by-digest=true,name-canonical=true,push=true"
    return [
        "docker", "buildx", "build",
        "--platform", platform,
        "--file", CONTAINERFILE,
        "--build-arg", f"VERSION={version}",
        "--build-arg", f"REVISION={revision}",
        "--label", f"org.opencontainers.image.created={created}",
        "--sbom", f"generator={SBOM_SCANNER}",
        "--provenance", "mode=max",
        "--metadata-file", metadata_file,
        "--output", output,
        ".",
    ]  # fmt: skip


def manifest_command(reference: str, version: str, digests: Sequence[str]) -> list[str]:
    """Creates the index of the platforms and tags it. The attestations of each platform are
    copied into the index."""
    return [
        "docker", "buildx", "imagetools", "create",
        "--tag", f"{reference}:{version}",
        *[f"{reference}@{digest}" for digest in digests],
    ]  # fmt: skip


def digest_from_metadata(text: str) -> str:
    """Reads the digest of the pushed image from the metadata file of buildx."""
    digest = json.loads(text).get("containerimage.digest", "")
    if not DIGEST_PATTERN.fullmatch(digest):
        raise ValueError("the build metadata has no image digest")
    return digest


def package_exists(run: Runner, owner: str) -> bool:
    """Whether the registry has this package at all, asked of the GitHub API."""
    path = f"orgs/{owner.lower()}/packages/container/{quote(IMAGE, safe='')}"
    try:
        run(["gh", "api", path, "--silent"], None, None)
    except subprocess.CalledProcessError as error:
        if NOT_FOUND.search(error.output or ""):
            return False
        raise
    return True


def lookup(run: Runner, command: Sequence[str], package_check: Callable[[], bool]) -> str:
    """Runs a lookup. Only "not found" raises Missing. Any other error stops the run.

    The registry answers "denied" for a package that does not exist yet. That counts as absent
    only when the GitHub API confirms that the package does not exist. A denied answer for a
    package that exists is an error: a push cannot tell, it would overwrite a published version.
    """
    try:
        return run(command, None, None)
    except subprocess.CalledProcessError as error:
        output = error.output or ""
        if NOT_FOUND.search(output):
            raise Missing from error
        if DENIED.search(output) and not package_check():
            raise Missing from error
        raise


def published_digest(run: Runner, owner: str, version: str) -> str | None:
    """The digest of the version that is already in the registry.

    None only when the registry says that the version is not there. A lookup that succeeds without
    exactly one digest raises ValueError.
    """
    reference = registry_path(owner, IMAGE)
    command = [
        "docker", "buildx", "imagetools", "inspect", f"{reference}:{version}",
        "--format", "{{.Manifest.Digest}}",
    ]  # fmt: skip
    try:
        output = lookup(run, command, lambda: package_exists(run, owner))
    except Missing:
        print(f"release: {reference}:{version} is not in the registry yet", file=sys.stderr)
        return None
    found = DIGEST_PATTERN.findall(output)
    if len(found) != 1:
        raise ValueError(f"the lookup of {reference}:{version} did not print exactly one digest")
    return found[0]


def is_signed(run: Runner, target: str, repository: str) -> bool:
    """Whether this workflow already signed this digest."""
    command = [
        "cosign", "verify",
        "--certificate-identity-regexp", signer_pattern(repository),
        "--certificate-oidc-issuer", OIDC_ISSUER,
        target,
    ]  # fmt: skip
    try:
        run(command, None, None)
    except subprocess.CalledProcessError as error:
        if NO_SIGNATURE.search(error.output or ""):
            return False
        raise
    return True


def sign_if_missing(run: Runner, reference: str, digest: str, repository: str) -> None:
    """Signs the index by digest, unless the workflow already did."""
    target = f"{reference}@{digest}"
    if not is_signed(run, target, repository):
        run(["cosign", "sign", "--yes", target], None, None)


def verify_tag(run: Runner, tag: str) -> None:
    """Before anything is built: the tag is a release tag on main."""
    version_from_tag(tag)
    try:
        run(["git", "merge-base", "--is-ancestor", f"refs/tags/{tag}", "origin/main"], None, None)
    except subprocess.CalledProcessError as error:
        raise ValueError(f"the tag {tag} is not an ancestor of main") from error


def release_image(run: Runner, tag: str, owner: str, revision: str, now: datetime) -> None:
    """The local build of both platforms. It pushes and signs nothing."""
    version = version_from_tag(tag or DEV_TAG)
    created = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    run(build_command(version, revision, owner, created), None, None)


def release_image_platform(
    run: Runner,
    platform: str,
    tag: str,
    owner: str,
    revision: str,
    now: datetime,
    directory: Path = DIGEST_DIR,
) -> None:
    """Builds one platform and pushes it by digest. A version that is in the registry is not
    built again, and its digest file stays empty."""
    version = version_from_tag(tag)
    target = digest_file(platform, directory)
    target.parent.mkdir(parents=True, exist_ok=True)
    if published_digest(run, owner, version) is not None:
        target.write_text("")
        return
    created = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    with tempfile.TemporaryDirectory() as tmp:
        metadata = Path(tmp) / "metadata.json"
        run(
            platform_command(platform, version, revision, owner, created, str(metadata)), None, None
        )
        digest = digest_from_metadata(metadata.read_text())
    target.write_text(digest)


def release_image_manifest(
    run: Runner, tag: str, owner: str, repository: str, directory: Path = DIGEST_DIR
) -> None:
    """Creates the index from the digests of the platforms, tags it and signs it. A version that
    is in the registry is only signed if it has no signature."""
    version = version_from_tag(tag)
    reference = registry_path(owner, IMAGE)
    digest = published_digest(run, owner, version)
    if digest is None:
        digests = []
        for platform in PLATFORMS:
            target = digest_file(platform, directory)
            found = target.read_text().strip() if target.is_file() else ""
            if not DIGEST_PATTERN.fullmatch(found):
                raise ValueError(f"{target} holds no image digest")
            digests.append(found)
        run(manifest_command(reference, version, digests), None, None)
        digest = published_digest(run, owner, version)
        if digest is None:
            raise ValueError(f"the index of {reference}:{version} is not in the registry")
    sign_if_missing(run, reference, digest, repository)


def subprocess_runner(
    command: Sequence[str], env: Mapping[str, str] | None = None, stdin: str | None = None
) -> str:
    """Runs a command, lets its output through and returns it. A failure keeps the output."""
    try:
        result = subprocess.run(  # noqa: S603
            list(command),
            check=False,
            env={**os.environ, **(env or {})},
            input=stdin,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except FileNotFoundError as error:
        # A tool that is not installed ends like in a shell, code 127.
        raise subprocess.CalledProcessError(
            127, list(command), output=f"{command[0]}: command not found"
        ) from error
    print(result.stdout, end="")
    if result.returncode != 0:
        raise subprocess.CalledProcessError(result.returncode, list(command), output=result.stdout)
    return result.stdout


def git_revision(run: Runner) -> str:
    """The full hash of the commit that is checked out."""
    revision = run(["git", "rev-parse", "HEAD"], None, None).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("git gave no commit hash")
    return revision


def main(argv: list[str], run: Runner = subprocess_runner) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    sub.add_parser("verify")
    sub.add_parser("image")
    platform = sub.add_parser("image-platform")
    platform.add_argument("platform", choices=PLATFORMS)
    sub.add_parser("image-manifest")
    args = parser.parse_args(argv[1:])

    env = os.environ
    tag = env.get("RELEASE_TAG", "")
    owner = env.get("REPO_OWNER", "")
    try:
        if args.step != "image":
            require_workflow(env)
        if args.step == "verify":
            verify_tag(run, tag)
        elif args.step == "image":
            release_image(run, tag, owner or DEV_OWNER, git_revision(run), datetime.now(UTC))
        elif args.step == "image-platform":
            release_image_platform(
                run, args.platform, tag, owner, git_revision(run), datetime.now(UTC)
            )
        else:
            release_image_manifest(run, tag, owner, env.get("GITHUB_REPOSITORY", ""))
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"release: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
