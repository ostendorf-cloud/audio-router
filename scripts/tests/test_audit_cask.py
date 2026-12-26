# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of audit_cask.py with a fake brew first on the PATH that logs its calls: the order of the
calls, a failing audit or style, and the cleanup on every exit path. The real brew is never
involved, so this proves the control flow only. That brew accepts the cask is what the cask-audit
CI job proves."""

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

# FAKE_FAIL names the subcommand that fails: audit, style, trust or tap.
# FAKE_TAPPED=yes makes "brew tap" list the scratch tap already.
# FAKE_TAP_LIST_FAILS=yes makes the "brew tap" listing fail.
FAKE_BREW = """\
import subprocess

if ARGS == ["tap"]:
    if os.environ.get("FAKE_TAP_LIST_FAILS") == "yes":
        sys.exit(int(os.environ.get("FAKE_EXIT", "1")))
    if os.environ.get("FAKE_TAPPED") == "yes":
        # The scratch tap first, then enough lines to fill a pipe buffer: a "brew tap | grep -q"
        # would end by SIGPIPE here.
        print("audio-router-ci/audit")
        for number in range(1, 40001):
            print(number)
    sys.exit(0)
log_call()
if os.environ.get("FAKE_FAIL") == ARGS[0]:
    sys.exit(int(os.environ.get("FAKE_EXIT", "1")))
if ARGS[0] == "tap":
    # The tapped checkout must hold the cask, committed.
    if not os.path.isfile(os.path.join(ARGS[2], "Casks", "audio-router.rb")):
        sys.exit(1)
    git = ["git", "-C", ARGS[2], "log", "--oneline"]
    sys.exit(subprocess.run(git, capture_output=True).returncode)
"""

REF = "audio-router-ci/audit/audio-router"
FULL = [
    "brew tap audio-router-ci/audit <dir>",
    f"brew trust --cask {REF}",
    f"brew audit --cask --strict {REF}",
    f"brew style --cask {REF}",
    f"brew untrust --cask {REF}",
    "brew untap --force audio-router-ci/audit",
]


class Audit(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "brew", FAKE_BREW)
        self.scratch = self.work / "tmp"
        self.scratch.mkdir()
        self.cask = self.work / "audio-router.rb"
        self.cask.write_text('cask "audio-router" do\nend\n', encoding="utf-8")

    def run_case(self, want_code: int, want_calls: list[str], env=None, cask: Path | None = None):
        environment = {"TMPDIR": str(self.scratch), **(env or {})}
        result = fake_tools.run_script(
            "audit_cask.py", [str(cask or self.cask)], fake_directory=self.fakes, env=environment
        )
        calls = [
            re.sub(r"tap audio-router-ci/audit \S+", "tap audio-router-ci/audit <dir>", c)
            for c in result.calls
        ]
        self.assertEqual(result.code, want_code, result.stderr)
        self.assertEqual(calls, want_calls)
        self.assertEqual(list(self.scratch.iterdir()), [], "a scratch directory is left behind")

    def test_audit_and_style_run_on_the_trusted_scratch_tap_and_everything_is_removed(self):
        self.run_case(0, FULL)

    def test_the_scratch_commit_ignores_the_signing_settings_of_the_host(self):
        # Every commit that git tries to sign fails here, so this passes only without signing.
        settings = {
            "commit.gpgsign": "true",
            "gpg.format": "openpgp",
            "gpg.program": "false",
        }
        env = {"GIT_CONFIG_COUNT": str(len(settings))}
        for index, (key, value) in enumerate(settings.items()):
            env[f"GIT_CONFIG_KEY_{index}"] = key
            env[f"GIT_CONFIG_VALUE_{index}"] = value
        self.run_case(0, FULL, env)

    def test_a_failing_audit_still_runs_style_and_fails_the_run(self):
        self.run_case(1, FULL, {"FAKE_FAIL": "audit"})

    def test_a_failing_style_fails_the_run(self):
        self.run_case(1, FULL, {"FAKE_FAIL": "style"})

    def test_a_failing_trust_stops_before_audit_and_still_untaps(self):
        want = [FULL[0], FULL[1], FULL[4], FULL[5]]
        self.run_case(1, want, {"FAKE_FAIL": "trust"})

    def test_a_failing_tap_removes_nothing_it_did_not_create(self):
        self.run_case(1, [FULL[0]], {"FAKE_FAIL": "tap"})

    def test_an_already_tapped_scratch_name_is_refused_and_left_alone(self):
        self.run_case(2, [], {"FAKE_TAPPED": "yes"})

    def test_a_failing_tap_listing_stops_the_run_instead_of_reading_as_not_tapped(self):
        self.run_case(1, [], {"FAKE_TAP_LIST_FAILS": "yes"})

    def test_a_failing_tap_trust_or_listing_passes_on_the_code_of_brew(self):
        cases = (
            ("tap", [FULL[0]], {}),
            ("trust", [FULL[0], FULL[1], FULL[4], FULL[5]], {}),
            ("list", [], {"FAKE_TAP_LIST_FAILS": "yes"}),
        )
        for fail, calls, extra in cases:
            with self.subTest(fail=fail):
                env = {"FAKE_EXIT": "7", **extra}
                if not extra:
                    env["FAKE_FAIL"] = fail
                self.run_case(7, calls, env)

    def test_a_missing_cask_is_refused(self):
        self.run_case(2, [], cask=self.work / "missing.rb")

    def test_an_empty_cask_is_refused(self):
        self.cask.write_text("", encoding="utf-8")
        self.run_case(2, [])

    def test_an_unexpected_cask_name_is_refused(self):
        bad = self.work / "Audio Router.rb"
        bad.write_text("x\n", encoding="utf-8")
        self.run_case(2, [], cask=bad)

    def test_a_missing_brew_is_refused(self):
        (self.fakes / "brew").unlink()
        result = fake_tools.run_script(
            "audit_cask.py", [str(self.cask)], env={"PATH": str(self.fakes)}
        )
        self.assertEqual(result.code, 2)
        self.assertIn("brew not found", result.stderr)

    def test_the_tap_name_comes_from_audit_tap(self):
        result = fake_tools.run_script(
            "audit_cask.py",
            [str(self.cask)],
            fake_directory=self.fakes,
            env={"AUDIT_TAP": "other/tap"},
        )
        self.assertEqual(result.code, 0, result.stderr)
        self.assertEqual(result.calls[1], "brew trust --cask other/tap/audio-router")

    def test_wrong_usage(self):
        self.assertEqual(
            fake_tools.run_script("audit_cask.py", [], fake_directory=self.fakes).code, 2
        )


if __name__ == "__main__":
    unittest.main()
