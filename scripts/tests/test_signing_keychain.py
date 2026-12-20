# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of signing_keychain.py with a fake security first on the PATH that logs its calls. The
secrets are fake sentinel values. The tests check the order of the calls, that a missing secret
fails before any keychain exists, that no secret value reaches stdout or stderr, that the decoded
.p12 is gone after every run, and the cleanup. The real security tool and a real certificate are
never involved: that the import works is what the release run proves."""

import base64
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

P12_CONTENT = "FAKE-P12-SENTINEL-c0ffee"
P12_BASE64 = base64.b64encode(P12_CONTENT.encode()).decode()
CERT_PASSWORD = "FAKE-PASSWORD-SENTINEL-beef"
IDENTITY = "Developer ID Application: Test Person (TEAM123456)"

# FAKE_FAIL names the subcommand that fails. FAKE_IDENTITY is what find-identity lists. import
# checks that it got the decoded .p12, readable by this user only.
FAKE_SECURITY = """\
import stat

log_call()
command = ARGS[0]
if os.environ.get("FAKE_FAIL") == command:
    print("security: " + command + " failed", file=sys.stderr)
    sys.exit(1)
if command == "create-keychain":
    open(ARGS[-1], "w").close()
elif command == "delete-keychain":
    os.remove(ARGS[1])
elif command == "import":
    path = ARGS[1]
    with open(path, encoding="utf-8") as handle:
        if handle.read() != os.environ["FAKE_P12_CONTENT"]:
            print("import: wrong .p12 content", file=sys.stderr)
            sys.exit(3)
    if stat.S_IMODE(os.stat(path).st_mode) != 0o600:
        print("import: .p12 is not 0600", file=sys.stderr)
        sys.exit(3)
    if stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode) != 0o700:
        print("import: folder is not 0700", file=sys.stderr)
        sys.exit(3)
elif command == "list-keychains":
    if len(ARGS) == 3:
        print('    "/Users/runner/Library/Keychains/login.keychain-db"')
        print('    "/Library/Keychains/System.keychain"')
elif command == "find-identity":
    identity = os.environ.get("FAKE_IDENTITY")
    if identity:
        print('  1) 0123456789ABCDEF0123456789ABCDEF01234567 "' + identity + '"')
        print("     1 valid identities found")
    else:
        print("     0 valid identities found")
"""

WANT_CREATE = [
    "security create-keychain -p <pw> <dir>/signing.keychain-db",
    "security set-keychain-settings -lut 21600 <dir>/signing.keychain-db",
    "security unlock-keychain -p <pw> <dir>/signing.keychain-db",
    "security import <tmp>/certificate.p12 -k <dir>/signing.keychain-db -f pkcs12 "
    f"-P {CERT_PASSWORD} -T /usr/bin/codesign",
    "security set-key-partition-list -S apple-tool:,apple: -s -k <pw> <dir>/signing.keychain-db",
    "security list-keychains -d user",
    "security list-keychains -d user -s <dir>/signing.keychain-db "
    "/Users/runner/Library/Keychains/login.keychain-db /Library/Keychains/System.keychain",
    "security find-identity -v -p codesigning <dir>/signing.keychain-db",
]


class Keychain(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "security", FAKE_SECURITY)
        self.runner_temp = self.work / "runner-temp"
        self.runner_temp.mkdir()
        self.keychain = self.work / "signing.keychain-db"

    def run_script(self, command: str, **env):
        environment = {
            "RUNNER_TEMP": str(self.runner_temp),
            "SIGNING_KEYCHAIN": str(self.keychain),
            "APPLE_CERT_P12_BASE64": P12_BASE64,
            "APPLE_CERT_PASSWORD": CERT_PASSWORD,
            "SIGNING_IDENTITY": IDENTITY,
            "FAKE_IDENTITY": IDENTITY,
            "FAKE_P12_CONTENT": P12_CONTENT,
            **env,
        }
        return fake_tools.run_script(
            "signing_keychain.py", [command], fake_directory=self.fakes, env=environment
        )

    def assert_no_secret(self, result):
        for secret in (P12_CONTENT, P12_BASE64, CERT_PASSWORD):
            self.assertNotIn(secret, result.output, "a secret value is in the output")

    def assert_no_leftovers(self):
        self.assertEqual(list(self.runner_temp.iterdir()), [], "files left in RUNNER_TEMP")

    def normalized(self, calls: list[str]) -> list[str]:
        out = []
        for call in calls:
            call = re.sub(r"-p [0-9a-f]{64} ", "-p <pw> ", call)
            call = re.sub(r"-k [0-9a-f]{64} ", "-k <pw> ", call)
            call = call.replace(str(self.work), "<dir>")
            call = re.sub(r"<dir>/runner-temp/audio-router-signing\.\w+/", "<tmp>/", call)
            out.append(call)
        return out

    def test_create(self):
        result = self.run_script("create")
        self.assertEqual(result.code, 0, result.output)
        self.assertEqual(self.normalized(result.calls), WANT_CREATE)
        self.assert_no_secret(result)
        self.assert_no_leftovers()
        self.assertTrue(self.keychain.is_file())
        self.assertIn(f"keychain ready: {self.keychain}", result.stdout)

    def test_create_uses_one_random_keychain_password(self):
        result = self.run_script("create")
        passwords = set()
        for call in result.calls:
            passwords.update(re.findall(r"(?:-p|-k) ([0-9a-f]{64}) ", call + " "))
        self.assertEqual(len(passwords), 1)

    def test_create_on_actions_masks_the_keychain_password(self):
        result = self.run_script("create", GITHUB_ACTIONS="true")
        self.assertEqual(result.code, 0, result.output)
        found = re.search(r"create-keychain -p ([0-9a-f]{64}) ", result.calls[0] + " ")
        self.assertIsNotNone(found)
        password = found.group(1)
        self.assertIn(f"::add-mask::{password}", result.stdout.splitlines())
        self.assertEqual(result.output.count(password), 1)
        self.assert_no_secret(result)

    def test_create_does_not_mask_outside_actions(self):
        self.assertNotIn("::add-mask::", self.run_script("create").stdout)

    def test_a_missing_secret_or_identity_fails_before_any_keychain_exists(self):
        for name in (
            "SIGNING_KEYCHAIN",
            "APPLE_CERT_P12_BASE64",
            "APPLE_CERT_PASSWORD",
            "SIGNING_IDENTITY",
        ):
            with self.subTest(name=name):
                result = self.run_script("create", **{name: ""})
                self.assertEqual(result.code, 1)
                self.assertEqual(result.calls, [])
                self.assertFalse(self.keychain.exists())
                self.assertIn(f"{name} is empty", result.output)
                self.assert_no_secret(result)
                self.assert_no_leftovers()

    def test_an_identity_that_is_not_developer_id(self):
        result = self.run_script("create", SIGNING_IDENTITY="Apple Development: Test Person (ABC)")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])

    def test_an_identity_not_in_the_p12(self):
        result = self.run_script(
            "create", FAKE_IDENTITY="Developer ID Application: Someone Else (OTHER12345)"
        )
        self.assertEqual(result.code, 1)
        self.assertIn("holds no valid code signing identity", result.stderr)
        self.assert_no_secret(result)
        self.assert_no_leftovers()

    def test_invalid_base64_fails_before_any_keychain_exists(self):
        result = self.run_script("create", APPLE_CERT_P12_BASE64="***not base64***")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])
        self.assertIn("is not valid base64", result.stderr)
        self.assert_no_leftovers()

    def test_base64_with_line_breaks_is_accepted(self):
        wrapped = "\n".join(P12_BASE64[i : i + 8] for i in range(0, len(P12_BASE64), 8))
        self.assertEqual(self.run_script("create", APPLE_CERT_P12_BASE64=wrapped).code, 0)

    def test_an_empty_p12_fails(self):
        result = self.run_script("create", APPLE_CERT_P12_BASE64="  ")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])
        self.assertIn("decodes to an empty file", result.stderr)
        self.assert_no_leftovers()

    def test_import_fails(self):
        result = self.run_script("create", FAKE_FAIL="import")
        self.assertEqual(result.code, 1)
        self.assert_no_secret(result)
        self.assert_no_leftovers()
        self.assertFalse(any(c.startswith("security set-key-partition-list") for c in result.calls))

    def test_the_keychain_exists_already(self):
        self.keychain.touch()
        result = self.run_script("create")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])

    def test_delete_removes_the_keychain_and_left_over_folders_and_nothing_else(self):
        self.keychain.touch()
        leftover = self.runner_temp / "audio-router-signing.AAAA1111"
        leftover.mkdir()
        (leftover / "AuthKey.p8").touch()
        (self.runner_temp / "other").mkdir()
        result = self.run_script("delete")
        self.assertEqual(result.code, 0, result.output)
        self.assertFalse(self.keychain.exists())
        self.assertFalse(leftover.exists())
        self.assertTrue((self.runner_temp / "other").is_dir())
        self.assertEqual(
            self.normalized(result.calls), ["security delete-keychain <dir>/signing.keychain-db"]
        )

    def test_delete_without_a_keychain(self):
        result = self.run_script("delete", SIGNING_KEYCHAIN="")
        self.assertEqual(result.code, 0, result.output)
        self.assertEqual(result.calls, [])

    def test_delete_fails(self):
        self.keychain.touch()
        result = self.run_script("delete", FAKE_FAIL="delete-keychain")
        self.assertEqual(result.code, 1)
        self.assertIn("cleanup failed", result.stderr)

    def test_unknown_command(self):
        self.assertEqual(self.run_script("rotate").code, 2)

    def test_wrong_usage(self):
        result = fake_tools.run_script("signing_keychain.py", [], fake_directory=self.fakes)
        self.assertEqual(result.code, 2)


class Signals(unittest.TestCase):
    """A canceled CI job sends SIGTERM. The decoded .p12 must not stay on disk."""

    def test_sigterm_and_sighup_remove_the_decoded_p12(self):
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=number.name), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                fakes = work / "bin"
                fakes.mkdir()
                runner_temp = work / "runner-temp"
                runner_temp.mkdir()
                marker = work / "started"
                # import is slow: it tells the test that the .p12 exists, then waits.
                fake_tools.install(
                    fakes,
                    "security",
                    f"""\
log_call()
if ARGS[0] == "import":
    open({str(marker)!r}, "w").close()
    import time
    time.sleep(60)
""",
                )
                environment = fake_tools.build_environment(
                    fakes,
                    work / "calls",
                    {
                        "RUNNER_TEMP": str(runner_temp),
                        "SIGNING_KEYCHAIN": str(work / "k.keychain-db"),
                        "APPLE_CERT_P12_BASE64": P12_BASE64,
                        "APPLE_CERT_PASSWORD": CERT_PASSWORD,
                        "SIGNING_IDENTITY": IDENTITY,
                    },
                )
                (work / "calls").touch()
                process = subprocess.Popen(
                    [sys.executable, str(fake_tools.SCRIPTS / "signing_keychain.py"), "create"],
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.addCleanup(process.kill)
                for _ in range(200):
                    if marker.exists():
                        break
                    time.sleep(0.05)
                self.assertTrue(marker.exists(), "the fake import never started")
                self.assertTrue(any(runner_temp.iterdir()), "the .p12 folder should exist now")
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=30), 128 + number)
                self.assertEqual(list(runner_temp.iterdir()), [], "the key files are left behind")


if __name__ == "__main__":
    unittest.main()
