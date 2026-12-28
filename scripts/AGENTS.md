# scripts

## Signing (issue 67)

- `sign_app.py` signs nested code first, then the app, always with the hardened runtime
  and `Resources/AudioRouter.entitlements`. Ad hoc without `SIGNING_IDENTITY`, Developer ID with a timestamp with it.
  `SIGNING_REQUIRED=true` forbids the ad hoc fallback.
- `verify_signature.py` is the signature part of `task bundle:verify` and `task bundle:zip`.
  `VERIFY_SIGNATURE` picks `any`, `developer-id` or `notarized`.
- `signing_keychain.py` creates and removes the temporary release keychain.
- `notarize.py` runs `notarytool` and `stapler`. `bundle_notarize.py` is `task bundle:notarize`: it reads the
  version and calls it.
- Each script has a `scripts/tests/test_*.py` module with fake tools from `scripts/tests/fake_tools.py`.
  `task check:signing-scripts` runs them (CI job `signing`).
- No script may print a secret value. The tests check that with sentinel values, keep them when a script changes.
- `notarize.py` polls for up to `NOTARY_TIMEOUT` (45m in the workflow). A timeout prints the submission id.
  `NOTARY_SUBMISSION_ID` continues that submission without an upload. The ticket only fits the same signed code.
- `app-release.yaml` passes the id from the manual input `notary-submission-id`.
  Only a run on a `refs/tags/v*` ref with a non-empty id signs, a branch with an id fails.
  An empty id keeps the ad hoc dry run.
- The entitlements file is empty on purpose, its comment gives the reasons. Add a key only with a documented
  reason in that comment.
  Not verified: whether the tap path needs `com.apple.security.device.audio-input` under the hardened runtime.
  0.1.0 already ran hardened without it.

## Bundle

- `bundle.py` and `Resources/` build `dist/audio-router.app` (`task bundle`).
  Only the `AudioRouterApp` product goes in, never `audio-router-proto`.
- `bundle_verify.py` is `task bundle:verify`, `bundle_zip.py` is `task bundle:zip`. Both call `verify_signature.main`.
  `app_bundle.py` holds what they share: `ARFullVersion`, the version pattern and the zip name.
- `render_branding.py` compiles `render-branding.swift`, the one Swift file here, and renders the branding PNGs.
  It has no test.
- `task check:bundle` runs `bundle`, `bundle:verify` and `bundle:zip`.
  It is not in `task check`, the `bundle` CI job runs it.
- `bundle.py` copies the menu bar PNGs into `Contents/Resources`, see `Resources/Branding/AGENTS.md`.

## Homebrew cask

- `render_cask.py`, `publish_homebrew_cask.py` and `audit_cask.py` are the Homebrew cask.
- The `homebrew` job of `app-release.yaml` renders `Casks/audio-router.rb` from the hash of the published zip
  and pushes it to `ostendorf-cloud/homebrew-tap`.
- The cask is generated: never edit it in the tap, change `render_cask.py`.
- Each script has a test module with a fake `gh` or `brew`, run by `task check:cask-scripts` (CI job `cask`).

## Core imports

- `check_core_imports.py` (`task check:core-imports`) fails when `Sources/RouterCore` imports more than `Foundation`
  and `Darwin`. It is a line check like the macro lint, `CoreImportTests` is the exact one.
  `test_check_core_imports.py` covers it.

## Macro lint

- `lint_swiftui_macros.py` (`task check:swiftui-macros`, CI job `swiftui-macros`) fails with file, line and reason
  when `Sources` holds a macro whose plugin ships with Xcode only. The list sits at the top of the file.
- Extend the list when a new SDK adds a macro from a plugin the Command Line Tools lack.
  Find them with `grep -rn externalMacro` in the swiftinterface files of every framework under
  `/Library/Developer/CommandLineTools/SDKs/MacOSX*.sdk/System/Library/Frameworks`.
  Macros of frameworks the app does not import, such as SwiftData or AppIntents, are not listed yet.
- It is a line check that drops `//` comments only. A macro name in a block comment or string fails closed.
  A name matches only with its sigil and as a whole word, so `@StateObject` or the type `Predicate` pass.
- Two contrived spellings escape it: a backticked name such as ``@`State` ``,
  and code after a string that holds `//` on the same line.
- `test_lint_swiftui_macros.py` runs it on temporary trees, and the task runs that test first.
- CI builds with Xcode, so the `build` job does not catch a macro. Only this lint does.

## Python scripts

Every script is Python 3.15, standard library only, with type hints. It starts with the license header and a
docstring with usage, environment and exit codes. `main(argv) -> int` returns the exit code, a shell never runs.
`check_commit_signatures.py` is the exception, it has `run(environment)`.
`ruff.toml` sets the rules, `task check:scripts-lint` runs `ruff check` and `ruff format --check`.

- External tools run through `app_bundle.run_tool` (`subprocess.run`) with an argument list.
  The tests compare those lists, keep them. A tool that is not installed gives code 127 like in a shell.
- `signing_keychain.py` and `notarize.py` turn SIGTERM and SIGHUP into an exit, so the decoded key files are removed.
- Plists are read with `plistlib`, also the entitlements and `Info.plist`. Only `plutil -lint` stays a tool call.
  So the tests run on Linux and the compare of the entitlements is semantic. `notarytool` prints JSON, read with `json`.
- The tests are `scripts/tests/test_*.py`, run by `task check:scripts-test` (`unittest`). They use no network.
  They are in `scripts/tests/` and not in `tests/`, see the deviations in `AGENTS.md`.
- A script with a tool is tested as a subprocess. `fake_tools.install` writes a fake tool into a temporary directory,
  `fake_tools.run_script` puts it first on `PATH` and returns the code, the output and the call log.
  A subprocess shows what the child tools print, which the sentinel checks need.
- `commit_msg.py` checks one message. The hook `hooks/git/commit-msg` is a thin wrapper around it.
  `check_commits.py` runs it over a range, `check_commit_signatures.py` asks GitHub for the verified state.
  A commit check reads the commits of the range only, never the old history.
- `license_files.py` is the one file set of `check_license_headers.py` and `check_license_spdx.py`.
  `check:license-headers` and `check:license-spdx` cover Swift, shell, Python, TypeScript and JavaScript files and
  the hooks, not YAML, Vue or CSS. The Vue and CSS files of `apps/docs` carry the header in their comment style anyway.
  The header is the copyright line and the SPDX line of `AGENTS.md`. `--fix` writes a missing one.
  The copies in other repositories check the SPDX line only. Here the copyright line is part of the check,
  because `addlicense` enforced it before, and YAML files are not covered.
- `check_agents_md.py` limits the length of every `AGENTS.md`. It replaces the shared task that is gone.
- `check_spelling.py` and `check_wording.py` are the copies of the other repositories, only the exempt paths differ.
  They read tracked and new files that are not ignored.
  `docs/04.reference/4.prototype-findings.md` and its German twin are exempt, they are the owner's template.
  Change a text, not the check, to fix a finding.
- The tests are `scripts/tests/test_*.py`, run by `task check:scripts-test` (`unittest`). They use no network.
  They are in `scripts/tests/` and not in `tests/`, see the deviations in `AGENTS.md`.

- `wordmark.py` writes the README wordmark: `python scripts/wordmark.py "Audio Router" --out .github/assets`.
  It comes from `ostendorf-cloud/skills`. The same two files are in `apps/docs/public`.
  `task check:wordmark` (`check_wordmark.py`) fails when a committed copy differs from what the script writes.
  The tests are `test_wordmark.py` and `test_check_wordmark.py`.

## Sites and chart

- `site_build.py` builds `apps/landing` or `apps/docs` with the placeholders of `build/<site>/build.env`.
- `site_server.py` serves a build for the browser tests and fills the static-server placeholders.
- `image_check.py` builds the site images and runs them hardened. It needs a container engine, CI only.
- `release_sites.py` publishes both images and the chart for `sites-release.yaml` (`task release:sites-*`).
  `test_release_sites.py` runs it with an injected runner, offline.
- `chart_kubeconform.py`, `chart_install.py` (throwaway k3s, CI only) and `install_helm_plugin.py` are the chart
  checks of `ostendorf-cloud/static-server`.
