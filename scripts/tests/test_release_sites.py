# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Offline tests of release_sites.py: an injected runner replaces docker, cosign, gh and git."""

from __future__ import annotations

import io
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import release_sites as ri  # noqa: E402

D1 = "sha256:" + "a" * 64
D2 = "sha256:" + "b" * 64
INDEX = "sha256:" + "c" * 64
REVISION = "0123456789abcdef0123456789abcdef01234567"
NOW = datetime(2026, 12, 20, 12, 0, 0, tzinfo=UTC)
REFERENCE = "ghcr.io/ostendorf-cloud/audio-router-landing"
# Lookups that succeed without exactly one digest.
UNCLEAR = (
    "",
    "WARNING: no digest here\n",
    f"{INDEX}\n{D1}\n",
    f"{INDEX}\n{INDEX}\n",
    INDEX[:-1] + "\n",
    INDEX + "a\n",
)
CHART_TEXT = 'name: audio-router\nversion: 1.2.3\nappVersion: "1.2.3"\n'
WORKFLOW_ENV = {"GITHUB_ACTIONS": "true", "GITHUB_WORKFLOW": "sites-release"}


def failure(output: str, code: int = 1) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(code, ["tool"], output=output)


class FakeRunner:
    """Records the calls. `answers` maps a prefix of the command to a result or an exception."""

    def __init__(self, answers: dict[str, object] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.answers = answers or {}

    def __call__(self, command, env=None, stdin=None) -> str:
        command = list(command)
        self.calls.append(command)
        text = " ".join(command)
        for prefix, answer in self.answers.items():
            if text.startswith(prefix):
                if isinstance(answer, list):
                    answer = answer.pop(0) if len(answer) > 1 else answer[0]
                if isinstance(answer, Exception):
                    raise answer
                if callable(answer):
                    return answer(command)
                return str(answer)
        return ""

    def starting(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.calls if c[: len(prefix)] == list(prefix)]


def metadata_writer(digest: str):
    def write(command: list[str]) -> str:
        Path(command[command.index("--metadata-file") + 1]).write_text(
            f'{{"containerimage.digest": "{digest}"}}'
        )
        return ""

    return write


class Pure(unittest.TestCase):
    def test_version_from_tag(self) -> None:
        self.assertEqual(ri.version_from_tag("v1.2.3"), "1.2.3")
        self.assertEqual(ri.version_from_tag("v1.2.3-rc.1"), "1.2.3-rc.1")
        for bad in ("1.2.3", "v1.2", "candidate-0123456789ab", "", "v1.2.3 "):
            with self.assertRaises(ValueError, msg=bad):
                ri.version_from_tag(bad)

    def test_platform_command(self) -> None:
        command = ri.platform_command(
            "landing", "linux/arm64", "1.2.3", REVISION, "Ostendorf-Cloud", "T", "m"
        )
        self.assertEqual(
            command,
            [
                "docker", "buildx", "build",
                "--platform", "linux/arm64",
                "--file", "build/landing/Containerfile",
                "--build-arg", "VERSION=1.2.3",
                "--build-arg", f"REVISION={REVISION}",
                "--label", "org.opencontainers.image.created=T",
                "--sbom", f"generator={ri.SBOM_SCANNER}",
                "--provenance", "mode=max",
                "--metadata-file", "m",
                "--output",
                f"type=image,name={REFERENCE},push-by-digest=true,name-canonical=true,push=true",
                ".",
            ],
        )  # fmt: skip
        self.assertIn(
            "sha256:e930c2697be77cb7271d316ecfa78768b5eac73de3b16018ed38eb0ea0b5a7cb",
            command[command.index("--sbom") + 1],
        )

    def test_build_command_pushes_nothing(self) -> None:
        command = ri.build_command("landing", "1.2.3", REVISION, "Ostendorf-Cloud", "T")
        self.assertEqual(
            command[:6],
            ["docker", "buildx", "build", "--platform", "linux/amd64,linux/arm64", "--file"],
        )
        self.assertEqual(command[-3:], ["--tag", f"{REFERENCE}:1.2.3", "."])
        for flag in ("--push", "--load", "--output"):
            self.assertNotIn(flag, command)

    def test_manifest_command(self) -> None:
        self.assertEqual(
            ri.manifest_command(REFERENCE, "1.2.3", [D1, D2]),
            [
                "docker", "buildx", "imagetools", "create",
                "--tag", f"{REFERENCE}:1.2.3",
                f"{REFERENCE}@{D1}", f"{REFERENCE}@{D2}",
            ],
        )  # fmt: skip

    def test_signer_pattern(self) -> None:
        pattern = re.compile(ri.signer_pattern("ostendorf-cloud/audio-router"))
        base = "https://github.com/ostendorf-cloud/audio-router/.github/workflows/"
        self.assertTrue(pattern.search(base + "sites-release.yaml@refs/tags/v0.2.0"))
        self.assertTrue(pattern.search(base + "sites-release.yaml@refs/tags/v0.2.0-rc.1"))
        self.assertTrue(pattern.search(base + "sites-release.yaml@refs/heads/main"))
        self.assertFalse(pattern.search(base + "sites-release.yaml@refs/heads/feature"))
        self.assertFalse(pattern.search(base + "app-release.yaml@refs/heads/main"))
        self.assertFalse(pattern.search(base + "sites-releaseXyaml@refs/heads/main"))
        self.assertFalse(
            pattern.search(
                base.replace("audio-router", "other") + "sites-release.yaml@refs/heads/main"
            )
        )
        with self.assertRaises(ValueError):
            ri.signer_pattern("not a repository")

    def test_digest_file_and_platform(self) -> None:
        self.assertEqual(
            ri.digest_file("landing", "linux/arm64", Path("d")), Path("d/landing-arm64")
        )
        with self.assertRaises(ValueError):
            ri.digest_file("landing", "linux/riscv64")

    def test_digest_from_metadata(self) -> None:
        self.assertEqual(ri.digest_from_metadata(f'{{"containerimage.digest": "{D1}"}}'), D1)
        with self.assertRaises(ValueError):
            ri.digest_from_metadata("{}")


class Lookup(unittest.TestCase):
    def published(self, answers: dict[str, object]) -> str | None:
        with redirect_stderr(io.StringIO()):
            return ri.published_digest(
                FakeRunner(answers), "ostendorf-cloud", "audio-router-landing", "1.2.3"
            )

    def test_present(self) -> None:
        self.assertEqual(self.published({"docker": f"{INDEX}\n"}), INDEX)

    def test_not_found(self) -> None:
        self.assertIsNone(self.published({"docker": failure("manifest unknown")}))

    def test_denied_with_existing_package_fails(self) -> None:
        with self.assertRaises(subprocess.CalledProcessError):
            self.published({"docker": failure("denied"), "gh": ""})

    def test_denied_without_package_is_missing(self) -> None:
        answers = {"docker": failure("denied"), "gh": failure("HTTP 404 Not Found")}
        self.assertIsNone(self.published(answers))

    def test_denied_and_package_lookup_fails(self) -> None:
        answers = {"docker": failure("denied"), "gh": failure("HTTP 500 server error")}
        with self.assertRaises(subprocess.CalledProcessError):
            self.published(answers)

    def test_only_the_real_not_found_answers_count_as_absent(self) -> None:
        for output in (
            f"ERROR: {REFERENCE}:1.2.3: not found",
            f"ERROR: {REFERENCE}:1.2.3-rc.1: not found",
            "MANIFEST_UNKNOWN: manifest unknown",
            "name unknown",
            "no such manifest",
        ):
            with self.subTest(output=output):
                self.assertIsNone(self.published({"docker": failure(output)}))

    def test_other_error_stops(self) -> None:
        for output in (
            "connection reset",
            "docker: command not found",
            'exec: "docker-credential-x": executable file not found in $PATH',
            f"ERROR: {REFERENCE}:1.2.404: connection reset by peer",
            f"ERROR: {REFERENCE}@{INDEX}: not found",
        ):
            with self.subTest(output=output), self.assertRaises(subprocess.CalledProcessError):
                self.published({"docker": failure(output)})

    def test_denied_and_missing_gh_stops(self) -> None:
        answers = {"docker": failure("denied"), "gh": failure("gh: command not found", 127)}
        with self.assertRaises(subprocess.CalledProcessError):
            self.published(answers)

    def test_a_lookup_without_exactly_one_digest_stops(self) -> None:
        for output in UNCLEAR:
            with self.subTest(output=output), self.assertRaises(ValueError):
                self.published({"docker": output})


class Steps(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "digests"

    def platform(self, run: FakeRunner, platform: str = "linux/amd64") -> None:
        with redirect_stderr(io.StringIO()):
            ri.release_image_platform(
                run, "landing", platform, "v1.2.3", "Ostendorf-Cloud", REVISION, NOW, self.dir
            )

    def manifest(self, run: FakeRunner) -> None:
        with redirect_stderr(io.StringIO()):
            ri.release_image_manifest(
                run,
                "landing",
                "v1.2.3",
                "Ostendorf-Cloud",
                "ostendorf-cloud/audio-router",
                self.dir,
            )

    def write_digests(self) -> None:
        self.dir.mkdir(parents=True)
        (self.dir / "landing-amd64").write_text(D1)
        (self.dir / "landing-arm64").write_text(D2 + "\n")

    def test_platform_builds_and_writes_digest(self) -> None:
        run = FakeRunner(
            {
                "docker buildx imagetools": failure("manifest unknown"),
                "docker buildx build": metadata_writer(D1),
            }
        )
        self.platform(run)
        self.assertEqual((self.dir / "landing-amd64").read_text(), D1)
        build = run.starting("docker", "buildx", "build")[0]
        self.assertEqual(build[build.index("--platform") + 1], "linux/amd64")
        self.assertIn("VERSION=1.2.3", build)

    def test_platform_skips_a_published_version(self) -> None:
        run = FakeRunner({"docker buildx imagetools": INDEX})
        self.platform(run, "linux/arm64")
        self.assertEqual(run.starting("docker", "buildx", "build"), [])
        self.assertEqual((self.dir / "landing-arm64").read_text(), "")

    def test_an_unclear_lookup_stops_before_anything_is_published(self) -> None:
        self.write_digests()
        for output in UNCLEAR:
            for step in (self.platform, self.manifest):
                run = FakeRunner({"docker buildx imagetools inspect": output})
                with self.subTest(output=output, step=step.__name__):
                    with self.assertRaises(ValueError):
                        step(run)
                    self.assertEqual(len(run.calls), 1)
        self.assertEqual((self.dir / "landing-amd64").read_text(), D1)

    def test_an_unclear_lookup_after_the_create_signs_nothing(self) -> None:
        self.write_digests()
        for output in UNCLEAR:
            run = FakeRunner(
                {"docker buildx imagetools inspect": [failure("manifest unknown"), output]}
            )
            with self.subTest(output=output):
                with self.assertRaises(ValueError):
                    self.manifest(run)
                self.assertEqual(run.starting("cosign"), [])

    def test_manifest_needs_both_digests(self) -> None:
        run = FakeRunner({"docker buildx imagetools inspect": failure("manifest unknown")})
        with self.assertRaises(ValueError):  # missing files
            self.manifest(run)
        self.write_digests()
        (self.dir / "landing-arm64").write_text("")
        with self.assertRaises(ValueError):  # empty file
            self.manifest(run)
        (self.dir / "landing-arm64").write_text("nonsense")
        with self.assertRaises(ValueError):  # invalid digest
            self.manifest(run)
        self.assertEqual(run.starting("docker", "buildx", "imagetools", "create"), [])

    def test_manifest_creates_and_signs(self) -> None:
        self.write_digests()
        run = FakeRunner(
            {
                "docker buildx imagetools inspect": [failure("manifest unknown"), INDEX],
                "cosign verify": failure("no signatures found"),
            }
        )
        self.manifest(run)
        self.assertEqual(
            run.starting("docker", "buildx", "imagetools", "create"),
            [ri.manifest_command(REFERENCE, "1.2.3", [D1, D2])],
        )
        self.assertEqual(
            run.starting("cosign", "sign"), [["cosign", "sign", "--yes", f"{REFERENCE}@{INDEX}"]]
        )
        verify = run.starting("cosign", "verify")[0]
        self.assertEqual(verify[1], "verify")
        self.assertIn("--certificate-identity-regexp", verify)
        self.assertEqual(verify[verify.index("--certificate-oidc-issuer") + 1], ri.OIDC_ISSUER)

    def test_manifest_does_not_sign_twice(self) -> None:
        self.write_digests()
        run = FakeRunner({"docker buildx imagetools inspect": [failure("manifest unknown"), INDEX]})
        self.manifest(run)
        self.assertEqual(run.starting("cosign", "sign"), [])

    def test_manifest_with_published_version_only_signs_when_unsigned(self) -> None:
        signed = FakeRunner({"docker buildx imagetools inspect": INDEX})
        self.manifest(signed)
        self.assertEqual(signed.starting("docker", "buildx", "imagetools", "create"), [])
        self.assertEqual(signed.starting("cosign", "sign"), [])
        unsigned = FakeRunner(
            {
                "docker buildx imagetools inspect": INDEX,
                "cosign verify": failure("no signatures found"),
            }
        )
        self.manifest(unsigned)
        self.assertEqual(unsigned.starting("docker", "buildx", "imagetools", "create"), [])
        self.assertEqual(len(unsigned.starting("cosign", "sign")), 1)

    def test_other_verify_error_stops(self) -> None:
        run = FakeRunner(
            {"docker buildx imagetools inspect": INDEX, "cosign verify": failure("boom")}
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.manifest(run)
        self.assertEqual(run.starting("cosign", "sign"), [])

    def test_verify_tag(self) -> None:
        ri.verify_tag(FakeRunner({"git show": CHART_TEXT}), "v1.2.3")
        run = FakeRunner({"git merge-base": failure("", 1)})
        with self.assertRaises(ValueError):
            ri.verify_tag(run, "v1.2.3")
        run = FakeRunner()
        with self.assertRaises(ValueError):
            ri.verify_tag(run, "candidate-0123456789ab")
        self.assertEqual(run.calls, [])

    def test_verify_refuses_a_tag_that_is_not_the_chart(self) -> None:
        for text in (
            CHART_TEXT.replace("version: 1.2.3", "version: 1.2.4"),
            CHART_TEXT.replace('appVersion: "1.2.3"', 'appVersion: "1.2.4"'),
            "name: audio-router\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                ri.verify_tag(FakeRunner({"git show": text}), "v1.2.3")

    def test_each_site_has_its_own_image(self) -> None:
        run = FakeRunner(
            {
                "docker buildx imagetools": failure("manifest unknown"),
                "docker buildx build": metadata_writer(D1),
            }
        )
        with redirect_stderr(io.StringIO()):
            ri.release_image_platform(
                run, "docs", "linux/amd64", "v1.2.3", "Ostendorf-Cloud", REVISION, NOW, self.dir
            )
        self.assertEqual((self.dir / "docs-amd64").read_text(), D1)
        build = run.starting("docker", "buildx", "build")[0]
        self.assertEqual(build[build.index("--file") + 1], "build/docs/Containerfile")
        self.assertIn(
            "ghcr.io/ostendorf-cloud/audio-router-docs,", build[build.index("--output") + 1]
        )


class Chart(unittest.TestCase):
    CHART = "ghcr.io/ostendorf-cloud/charts/audio-router"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dist = Path(tmp.name) / "dist"
        self.chart_file = Path(tmp.name) / "Chart.yaml"
        self.chart_file.write_text(CHART_TEXT)
        self.pauses: list[float] = []

    def chart(self, run: FakeRunner, publish: bool = True, tag: str = "v1.2.3") -> None:
        ri.release_chart(
            run,
            tag,
            "Ostendorf-Cloud",
            "ostendorf-cloud/audio-router",
            publish,
            self.dist,
            self.chart_file,
            self.pauses.append,
        )

    def test_without_publish_it_only_packages(self) -> None:
        run = FakeRunner()
        self.chart(run, publish=False)
        self.assertEqual([call[:2] for call in run.calls], [["helm", "package"]])

    def test_pushes_a_missing_chart_and_signs_its_digest(self) -> None:
        run = FakeRunner(
            {
                "helm pull": failure(f"Error: {self.CHART}:1.2.3: not found"),
                "helm push": f"Digest: {INDEX}\n",
                "cosign verify": failure("no signatures found"),
            }
        )
        self.chart(run)
        self.assertEqual(
            run.starting("helm", "push")[0][2:],
            [str(self.dist / "audio-router-1.2.3.tgz"), "oci://ghcr.io/ostendorf-cloud/charts"],
        )
        self.assertEqual(
            run.starting("cosign", "sign"),
            [["cosign", "sign", "--yes", f"{self.CHART}@{INDEX}"]],
        )

    def test_a_published_chart_is_never_overwritten(self) -> None:
        run = FakeRunner({"helm pull": f"Digest: {INDEX}\n"})
        self.chart(run)
        self.assertEqual(run.starting("helm", "push"), [])
        self.assertEqual(run.starting("cosign", "sign"), [])

    def test_the_push_is_tried_three_times(self) -> None:
        run = FakeRunner(
            {"helm pull": failure("manifest unknown"), "helm push": failure("timeout")}
        )
        with self.assertRaises(subprocess.CalledProcessError):
            self.chart(run)
        self.assertEqual(len(run.starting("helm", "push")), 3)
        self.assertEqual(len(self.pauses), 2)

    def test_another_lookup_error_pushes_nothing(self) -> None:
        run = FakeRunner({"helm pull": failure("connection reset")})
        with self.assertRaises(subprocess.CalledProcessError):
            self.chart(run)
        self.assertEqual(run.starting("helm", "push"), [])

    def test_a_tag_that_is_not_the_chart_packages_nothing(self) -> None:
        run = FakeRunner()
        with self.assertRaises(ValueError):
            self.chart(run, tag="v1.2.4")
        self.assertEqual(run.calls, [])

    def test_the_chart_of_the_repository_is_readable(self) -> None:
        version, app_version = ri.chart_versions(ri.CHART_FILE.read_text())
        self.assertEqual(version, app_version)


class Main(unittest.TestCase):
    def run_main(self, args: list[str], env: dict[str, str], run: FakeRunner) -> tuple[int, str]:
        err = io.StringIO()
        with (
            mock.patch.dict("os.environ", env, clear=True),
            redirect_stderr(err),
            redirect_stdout(io.StringIO()),
        ):
            code = ri.main(["release_sites.py", *args], run)
        return code, err.getvalue()

    def test_publishing_steps_refuse_outside_the_workflow(self) -> None:
        env = {"RELEASE_TAG": "v1.2.3", "REPO_OWNER": "ostendorf-cloud"}
        for args in (
            ["verify"],
            ["image-platform", "landing", "linux/amd64"],
            ["image-manifest", "docs"],
            ["--publish", "chart"],
        ):
            for extra in (
                {},
                {"GITHUB_ACTIONS": "true"},
                {**WORKFLOW_ENV, "GITHUB_WORKFLOW": "release"},
            ):
                run = FakeRunner()
                code, message = self.run_main(args, {**env, **extra}, run)
                self.assertEqual(code, 1, (args, extra))
                self.assertIn("sites-release", message)
                self.assertEqual(run.calls, [])

    def test_verify_runs_in_the_workflow(self) -> None:
        run = FakeRunner({"git show": CHART_TEXT})
        code, _ = self.run_main(["verify"], {**WORKFLOW_ENV, "RELEASE_TAG": "v1.2.3"}, run)
        self.assertEqual(code, 0)
        self.assertEqual(run.calls[0][:3], ["git", "merge-base", "--is-ancestor"])

    def test_verify_refuses_a_tag_not_on_main(self) -> None:
        run = FakeRunner({"git merge-base": failure("")})
        code, message = self.run_main(["verify"], {**WORKFLOW_ENV, "RELEASE_TAG": "v1.2.3"}, run)
        self.assertEqual(code, 1)
        self.assertIn("not an ancestor of main", message)

    def test_image_builds_locally_and_pushes_nothing(self) -> None:
        run = FakeRunner({"git rev-parse": REVISION})
        code, _ = self.run_main(["image", "landing"], {"REPO_OWNER": "Ostendorf-Cloud"}, run)
        self.assertEqual(code, 0)
        build = run.starting("docker", "buildx", "build")[0]
        self.assertIn("VERSION=0.0.0-dev", build)
        self.assertIn("linux/amd64,linux/arm64", build)
        for flag in ("--push", "--load", "--output", "--sbom"):
            self.assertNotIn(flag, build)
        self.assertEqual(run.starting("cosign"), [])
        self.assertEqual(run.starting("gh"), [])

    def test_image_defaults_the_owner(self) -> None:
        run = FakeRunner({"git rev-parse": REVISION})
        self.assertEqual(self.run_main(["image", "landing"], {}, run)[0], 0)
        build = run.starting("docker", "buildx", "build")[0]
        self.assertEqual(build[build.index("--tag") + 1], f"{REFERENCE}:0.0.0-dev")

    def test_image_uses_a_given_tag(self) -> None:
        run = FakeRunner({"git rev-parse": REVISION})
        env = {"REPO_OWNER": "ostendorf-cloud", "RELEASE_TAG": "v1.2.3"}
        self.assertEqual(self.run_main(["image", "landing"], env, run)[0], 0)
        self.assertIn("VERSION=1.2.3", run.starting("docker", "buildx", "build")[0])


if __name__ == "__main__":
    unittest.main()
