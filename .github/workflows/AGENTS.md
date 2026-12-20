# Workflows

- `codeql.yaml` scans the workflow files only (language `actions`).
  It runs on Linux without a build, so Swift code is not scanned yet.
- The workflows were copied from `ostendorf-cloud/burnlink/.github/workflows`. The pins now are
  `actions/checkout` v7.0.1, `jdx/mise-action` v5.5.0, `actions/upload-artifact` v7.0.2,
  `actions/create-github-app-token` v3.4.0 and `ostendorf-cloud/release-me/action` v0.5.3.
  `codeql.yaml`, `scorecard.yaml` and `dependency-review` come from `ostendorf-cloud/windkraft` and keep its pins of
  `github/codeql-action`, `ossf/scorecard-action` and `actions/dependency-review-action`. Renovate moves all pins.
- No workflow calls a reusable workflow of `ostendorf-cloud/workflows`: that repository is empty. The jobs
  `renovate-config`, `license` and the `signoff` job of `dco.yaml` are local jobs with the names of the old checks.
- `release-me.yaml` (repository root) has no `files` list, because a Swift package has no version file.
  The version lives in the git tag and `CHANGELOG.md`.
- `release.yaml` builds and publishes no binary.
- `renovate.json` holds the whole Renovate config. `renovate-config` validates it with a pinned `renovate`.
  There is no `renovate.yaml`, the Renovate app runs it.
- Local builds, the `bundle` CI job and a manual dry run of `app-release.yaml` are signed ad hoc,
  because only a release run gets the signing secrets. They are not notarized.
- `app-release.yaml` signs with the Developer ID, notarizes, staples and attaches the arm64 zip to a published
  release. It runs `task bundle`, `task bundle:verify`, `task bundle:zip`, `task bundle:notarize`, then
  `task bundle:verify` and `task bundle:zip` again on the stapled app. A missing secret fails the release.
- Its `verify-asset` job downloads the published zip and `.sha256`, checks the hash, compares it
  with the hash the `bundle` job recorded and runs
  `VERIFY_SIGNATURE=notarized python scripts/verify_signature.py` on the unzipped app.
- Its `homebrew` job pushes the cask to the tap with a token of the release app scoped to `homebrew-tap`.
- The scripts are Python. The jobs `bundle`, `signing`, `swiftui-macros`, `cask` and `cask-audit` of `check.yaml`
  and the `bundle` job of `app-release.yaml` install `task python`. `verify-asset` and `homebrew` install `python` only.
  All of them get the version from `mise.toml`.
- The job order is `bundle`, `verify-asset`, `homebrew`. The kinds of run:
  - A release event runs all three. `verify-asset` follows a successful `bundle`, `homebrew` follows a
    successful `verify-asset`.
  - The notary resume run (manual, on a tag, with `notary-submission-id`) runs `bundle` and `verify-asset`.
    It does not start `homebrew`.
  - A manual `cask-tag` run on the default branch skips `bundle`, runs `verify-asset` on the asset of that tag
    and starts `homebrew` only after it succeeded. A failed check pushes no cask.
  - A dry run (manual, empty `cask-tag`) runs `bundle` only and publishes nothing.
- A `cask-tag` run has no `bundle` job to compare with, so `verify-asset` leaves the recorded hash comparison out.
  The `.sha256` check, the signature and the notarization checks stay.
  A tag whose asset is not signed with a Developer ID, notarized and stapled fails the check and gets no cask.
  That is intended, it covers the ad hoc signed v0.1.0.
- `verify-asset` outputs the sha256 of the zip it verified, set only after every check passed.
  `homebrew` takes `ZIP_SHA256` from the `bundle` job on a release event and from `verify-asset` on a `cask-tag`
  run, with `VERIFY_MODE=hash` on both. So the zip pushed into the cask is the zip that was checked.
- A `cask-tag` run checks out the commit it started on (`github.sha`, on the default branch), never the tag input.
  The check uses the current `scripts/verify_signature.py` and `Resources/AudioRouter.entitlements`.
  An older release signed with other entitlements fails the check.
  The alternative, the scripts of the tag, would trust old code.
- The cask strips no quarantine attribute. A notarized release should open without a Gatekeeper warning.
  Not verified until the first notarized release ran.
- `check.yaml` has one job per check and each job runs one task, `task check:<name>`.
  The jobs `fmt`, `build`, `test`, `bundle`, `markdownlint`, `yamllint` and `actionlint` keep their ids, because
  the ruleset on `main` requires them by that name. Renaming one blocks every pull request until `infrastructure`
  changes. So they only run the new task. The jobs `license`, `renovate-config` and the `signoff` job of
  `dco.yaml` keep their full names for the same reason. `license` runs the task of `license-headers`, and `signoff`
  the task of `commit-signoff`.
  A later change switches the required list to the new job names and removes the duplicates.
- `commit-subjects` and `commit-signoff` run on pull requests only and check the commits of the pull request,
  never the old history. `commit-signatures` reads the commits from the GitHub API with the job token.
- `dependency-review` is the one job without a task.
- `scorecard.yaml` runs on `main` and weekly and uploads the SARIF result to code scanning.
- `bundle:verify` keeps its name, because `app-release.yaml` calls it.
- The jobs `docs-build`, `docs-i18n`, `docs-lint`, `docs-links`, `docs-test`, `docs-typecheck` and `wordmark` each run
  the task `check:<name>` of the same name (`docs-build` runs `check:docs-build`). They build the docs site and deploy
  nothing.
