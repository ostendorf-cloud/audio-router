# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of publish_homebrew_cask.py. A fake gh first on the PATH stands in for the GitHub CLI and
logs every call with the token it ran under, so these run offline and never touch a real release
or tap. The tokens are dummy strings, never real credentials."""

import hashlib
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402
import render_cask  # noqa: E402

# The fake gh is steered by environment variables, one per behavior:
#   FAKE_DRAFT          false (default) or true
#   FAKE_PRERELEASE     the isPrerelease answer (default false)
#   FAKE_VIEW_FAILS     set: "release view" fails
#   FAKE_DOWNLOAD_FAILS set: "release download" fails
#   FAKE_ZIP            the bytes of the release zip
#   FAKE_SUMS           the content of the release's .sha256 file
#   FAKE_TAP_STATE      missing (404), present, error (HTTP 502)
#   FAKE_TAP_FILE       the content the tap holds when present
#   FAKE_PUT_FAILS      set: the contents PUT fails
# Every call is logged as "<token> gh <args>", the content of a PUT is written to the file named
# by FAKE_PUT_CONTENT instead of the log.
FAKE_GH = """\
shown = []
for arg in ARGS:
    if arg.startswith("content="):
        with open(os.environ["FAKE_PUT_CONTENT"], "w", encoding="utf-8") as handle:
            handle.write(arg[len("content="):])
        shown.append("content=<base64>")
    else:
        shown.append(arg)
log(" ".join([os.environ.get("GH_TOKEN", "none"), "gh", *shown]))

env = os.environ
if ARGS[:2] == ["release", "view"]:
    if env.get("FAKE_VIEW_FAILS"):
        print("fake gh: release view failed", file=sys.stderr)
        sys.exit(1)
    print(env.get("FAKE_DRAFT", "false"), env.get("FAKE_PRERELEASE", "false"))
    sys.exit(0)
if ARGS[:2] == ["release", "download"]:
    if env.get("FAKE_DOWNLOAD_FAILS"):
        print("fake gh: download failed", file=sys.stderr)
        sys.exit(1)
    directory = ARGS[ARGS.index("--dir") + 1]
    pattern = ARGS[ARGS.index("--pattern") + 1]
    if pattern.endswith(".zip"):
        with open(os.path.join(directory, pattern), "w", encoding="utf-8", newline="") as handle:
            handle.write(env["FAKE_ZIP"])
    elif pattern.endswith(".zip.sha256"):
        with open(os.path.join(directory, pattern), "w", encoding="utf-8", newline="") as handle:
            handle.write(env["FAKE_SUMS"] + "\\n")
    else:
        print("fake gh: unknown pattern " + pattern, file=sys.stderr)
        sys.exit(1)
    sys.exit(0)
if ARGS[0] == "api":
    if "PUT" in ARGS:
        if env.get("FAKE_PUT_FAILS"):
            print("fake gh: put failed (HTTP 403)", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    if "Accept: application/vnd.github.raw+json" in ARGS:
        sys.stdout.write(env["FAKE_TAP_FILE"].rstrip("\\n") + "\\n")
        sys.exit(0)
    state = env["FAKE_TAP_STATE"]
    if state == "missing":
        print("gh: Not Found (HTTP 404)", file=sys.stderr)
        sys.exit(1)
    if state == "error":
        print("gh: Bad Gateway (HTTP 502)", file=sys.stderr)
        sys.exit(1)
    print("abc123")
    sys.exit(0)
print("fake gh: unexpected call: " + " ".join(ARGS), file=sys.stderr)
sys.exit(1)
"""

ENDPOINT = "repos/ostendorf-cloud/homebrew-tap/contents/Casks/audio-router.rb"
VIEW_JQ = '"\\(.isDraft) \\(.isPrerelease)"'


def sha_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def cask_for(version: str, digest: str) -> str:
    return render_cask.render(version, digest)


def view(tag: str = "v1.0.0") -> str:
    return f"release-token gh release view {tag} --json isDraft,isPrerelease --jq {VIEW_JQ}"


def downloads(tag: str = "v1.0.0") -> list[str]:
    version = tag.removeprefix("v")
    return [
        f"release-token gh release download {tag} --pattern audio-router-{version}-arm64.zip "
        "--dir <dir> --clobber",
        f"release-token gh release download {tag} "
        f"--pattern audio-router-{version}-arm64.zip.sha256 "
        "--dir <dir> --clobber",
    ]


GET_SHA = f"tap-token gh api {ENDPOINT}?ref=main --jq .sha"
GET_RAW = f"tap-token gh api -H Accept: application/vnd.github.raw+json {ENDPOINT}?ref=main"


def put(version: str = "1.0.0") -> str:
    return (
        f"tap-token gh api -X PUT {ENDPOINT} -f message=audio-router {version} -f branch=main "
        "-f content=<base64>"
    )


class Publish(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "gh", FAKE_GH)
        self.scratch = self.work / "tmp"
        self.scratch.mkdir()
        self.put_content = self.work / "put-content"
        self.zip = "zip bytes of 1.0.0"
        self.env = {
            "GH_TOKEN": "release-token",
            "TAP_TOKEN": "tap-token",
            "TMPDIR": str(self.scratch),
            "FAKE_PUT_CONTENT": str(self.put_content),
            "FAKE_DRAFT": "false",
            "FAKE_PRERELEASE": "false",
            "FAKE_TAP_STATE": "missing",
            "FAKE_ZIP": self.zip,
            "ZIP_SHA256": sha_of(self.zip),
            "FAKE_SUMS": f"{sha_of(self.zip)}  audio-router-1.0.0-arm64.zip",
            "FAKE_TAP_FILE": cask_for("0.1.0", sha_of("old")),
        }

    def run_case(self, tag: str, want_code: int, want_stderr: str, want_calls: list[str], **env):
        environment = {"TAG": tag, **self.env, **env}
        environment = {key: value for key, value in environment.items() if value is not None}
        result = fake_tools.run_script(
            "publish_homebrew_cask.py", fake_directory=self.fakes, env=environment
        )
        self.assertEqual(result.code, want_code, result.stderr)
        if want_stderr:
            self.assertIn(want_stderr, result.stderr)
        calls = [re.sub(r"--dir \S+", "--dir <dir>", call) for call in result.calls]
        self.assertEqual(calls, want_calls)
        self.assertNotIn("tap-token", result.output, "the tap token reached the output")
        self.assertEqual(list(self.scratch.iterdir()), [], "a scratch directory is left behind")
        return result

    def test_a_missing_cask_is_created_without_a_sha(self):
        self.run_case("v1.0.0", 0, "", [view(), *downloads(), GET_SHA, f"{put()} --silent"])
        want = cask_for("1.0.0", self.env["ZIP_SHA256"])
        import base64

        self.assertEqual(self.put_content.read_text(), base64.b64encode(want.encode()).decode())

    def test_an_outdated_cask_is_updated_with_the_sha_it_replaces(self):
        self.run_case(
            "v1.0.0",
            0,
            "",
            [view(), *downloads(), GET_SHA, GET_RAW, f"{put()} -f sha=abc123 --silent"],
            FAKE_TAP_STATE="present",
        )

    def test_an_identical_cask_is_left_alone_a_rerun_changes_nothing(self):
        self.run_case(
            "v1.0.0",
            0,
            "",
            [view(), *downloads(), GET_SHA, GET_RAW],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE=cask_for("1.0.0", self.env["ZIP_SHA256"]),
        )

    def test_a_newer_cask_in_the_tap_is_not_replaced(self):
        self.run_case(
            "v1.0.0",
            1,
            "refusing to put an older cask back",
            [view(), *downloads(), GET_SHA, GET_RAW],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE=cask_for("2.0.0", sha_of("newer")),
        )

    def test_versions_compare_by_number_1_0_10_is_newer_than_1_0_0(self):
        self.run_case(
            "v1.0.0",
            1,
            "refusing to put an older cask back",
            [view(), *downloads(), GET_SHA, GET_RAW],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE=cask_for("1.0.10", sha_of("newer")),
        )

    def test_versions_compare_by_number_1_0_10_replaces_1_0_9(self):
        # Text order would rank 1.0.9 above 1.0.10 and refuse this push.
        zip_bytes = "zip bytes of 1.0.10"
        self.run_case(
            "v1.0.10",
            0,
            "",
            [
                view("v1.0.10"),
                *downloads("v1.0.10"),
                GET_SHA,
                GET_RAW,
                f"{put('1.0.10')} -f sha=abc123 --silent",
            ],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE=cask_for("1.0.9", sha_of("older")),
            FAKE_ZIP=zip_bytes,
            ZIP_SHA256=sha_of(zip_bytes),
            FAKE_SUMS=f"{sha_of(zip_bytes)}  audio-router-1.0.10-arm64.zip",
        )

    def test_the_manual_downgrade_input_replaces_a_newer_cask(self):
        self.run_case(
            "v1.0.0",
            0,
            "",
            [view(), *downloads(), GET_SHA, GET_RAW, f"{put()} -f sha=abc123 --silent"],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE=cask_for("2.0.0", sha_of("newer")),
            ALLOW_DOWNGRADE="true",
        )

    def test_a_tap_cask_without_a_version_stops_the_push(self):
        self.run_case(
            "v1.0.0",
            1,
            "cannot read the version",
            [view(), *downloads(), GET_SHA, GET_RAW],
            FAKE_TAP_STATE="present",
            FAKE_TAP_FILE="cask without a version line",
        )

    def test_a_failing_tap_read_is_not_taken_for_a_missing_cask(self):
        self.run_case(
            "v1.0.0",
            1,
            "cannot read Casks/audio-router.rb",
            [view(), *downloads(), GET_SHA],
            FAKE_TAP_STATE="error",
        )

    def test_a_zip_that_differs_from_the_recorded_hash_is_not_pushed(self):
        self.run_case(
            "v1.0.0",
            1,
            "differs from the zip hash recorded by the bundle job or the verify-asset job",
            [view(), *downloads()],
            ZIP_SHA256=sha_of("another build"),
        )

    def test_a_zip_that_differs_from_the_release_sha256_is_not_pushed(self):
        self.run_case(
            "v1.0.0",
            1,
            "does not match the release's",
            [view(), *downloads()],
            FAKE_SUMS=f"{sha_of('another build')}  audio-router-1.0.0-arm64.zip",
        )

    def test_a_sha256_file_for_another_zip_is_not_accepted(self):
        self.run_case(
            "v1.0.0",
            1,
            "does not match the release's",
            [view(), *downloads()],
            FAKE_SUMS=f"{self.env['ZIP_SHA256']}  audio-router-9.9.9-arm64.zip",
        )

    def test_the_hash_mode_without_a_recorded_hash_stops(self):
        self.run_case(
            "v1.0.0",
            1,
            "by the bundle job or the verify-asset job of this run",
            [view(), *downloads()],
            ZIP_SHA256=None,
        )

    def test_the_checksums_mode_verifies_against_the_release_sha256_alone(self):
        self.run_case(
            "v1.0.0",
            0,
            "",
            [view(), *downloads(), GET_SHA, f"{put()} --silent"],
            ZIP_SHA256=None,
            VERIFY_MODE="checksums",
        )

    def test_the_checksums_mode_refuses_a_wrong_sha256(self):
        self.run_case(
            "v1.0.0",
            1,
            "does not match the release's",
            [view(), *downloads()],
            VERIFY_MODE="checksums",
            FAKE_SUMS=f"{sha_of('another build')}  audio-router-1.0.0-arm64.zip",
        )

    def test_an_unknown_verify_mode_stops_before_any_call(self):
        self.run_case("v1.0.0", 1, "unknown VERIFY_MODE", [], VERIFY_MODE="other")

    def test_a_pre_release_is_skipped_by_the_release_own_flag(self):
        self.run_case("v1.0.0", 0, "", [view()], FAKE_PRERELEASE="true")

    def test_a_draft_is_refused(self):
        self.run_case("v1.0.0", 1, "is a draft", [view()], FAKE_DRAFT="true")

    def test_a_release_that_cannot_be_read_is_refused(self):
        self.run_case("v1.0.0", 1, "cannot read the release", [view()], FAKE_VIEW_FAILS="1")

    def test_a_tag_that_is_not_a_release_tag_stops_before_any_call(self):
        self.run_case("main", 1, "is not a release tag", [])

    def test_a_build_tag_the_release_does_not_flag_as_pre_release_is_refused(self):
        self.run_case("v1.0.0+build", 1, "not a plain", [view("v1.0.0+build")])

    def test_a_failing_download_stops_the_push(self):
        self.run_case(
            "v1.0.0", 1, "cannot download", [view(), downloads()[0]], FAKE_DOWNLOAD_FAILS="1"
        )

    def test_a_failing_push_fails_the_run(self):
        self.run_case(
            "v1.0.0",
            1,
            "cannot push",
            [view(), *downloads(), GET_SHA, f"{put()} --silent"],
            FAKE_PUT_FAILS="1",
        )

    def test_a_tag_that_render_cask_refuses_exits_with_2(self):
        sums = f"{self.env['ZIP_SHA256']}  audio-router-01.0.0-arm64.zip"
        result = self.run_case(
            "v01.0.0",
            2,
            "version '01.0.0' is not MAJOR.MINOR.PATCH",
            [view("v01.0.0"), *downloads("v01.0.0")],
            FAKE_SUMS=sums,
        )
        self.assertNotIn("Traceback", result.stderr)

    def test_a_missing_tag_or_tap_token_stops(self):
        for name in ("TAG", "TAP_TOKEN"):
            with self.subTest(name=name):
                environment = {**self.env, "TAG": "v1.0.0"}
                environment.pop(name)
                result = fake_tools.run_script(
                    "publish_homebrew_cask.py", fake_directory=self.fakes, env=environment
                )
                self.assertEqual(result.code, 1)
                self.assertIn(f"{name} is required", result.stderr)
                self.assertEqual(result.calls, [])


if __name__ == "__main__":
    unittest.main()
