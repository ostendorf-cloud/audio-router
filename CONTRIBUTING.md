# Contributing

Thank you for considering a contribution to Audio Router.

## Proposing a change

Open an issue before starting a non-trivial change. Describe the problem and the approach, and
wait for discussion before writing code. A trivial fix, such as a typo or a small documentation
clarification, can skip straight to a pull request.

Read the constraints in `AGENTS.md` first. They cover the audio thread, the teardown order and
the tap mode, and a change that breaks them will not be merged.

## Commit and pull request conventions

Commit subjects and pull request titles follow
[Conventional Commits](https://www.conventionalcommits.org). release-me parses them to decide the
next version.

- The subject is `<type>(<scope>): <what changed>`, at most 72 characters, without a full stop.
  The scope is optional. The types are `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`,
  `chore` and `revert`.
- Every commit carries a `Signed-off-by` line (`git commit -s`) and a verified signature (`git commit -S`).
- A commit message names no AI tool as author or co-author and has no generated-by line.
- `task setup` installs the `commit-msg` hook that checks the subject, the sign-off and the last rule
  before the commit is made. The hook needs `python3`. CI runs the same checks on the commits of a pull request.

Branch names follow `<type>/<issue-number>-<slug>`, for example `fix/12-teardown-on-sighup`.

## Developer Certificate of Origin

Every commit needs a `Signed-off-by` trailer. Add it with `git commit -s`.

```text
Developer Certificate of Origin
Version 1.1

Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

Everyone is permitted to copy and distribute verbatim copies of this
license document, but changing it is not allowed.


Developer's Certificate of Origin 1.1

By making a contribution to this project, I certify that:

(a) The contribution was created in whole or in part by me and I
    have the right to submit it under the open source license
    indicated in the file; or

(b) The contribution is based upon previous work that, to the best
    of my knowledge, is covered under an appropriate open source
    license and I have the right under that license to submit that
    work with modifications, whether created in whole or in part
    by me, under the same open source license (unless I am
    permitted to submit under a different license), as indicated
    in the file; or

(c) The contribution was provided directly to me by some other
    person who certified (a), (b) or (c) and I have not modified
    it.

(d) I understand and agree that this project and the contribution
    are public and that a record of the contribution (including all
    personal information I submit with it, including my sign-off) is
    maintained indefinitely and may be redistributed consistent with
    this project or the open source license(s) involved.
```

Signing off means you certify that you wrote the change, or otherwise have the right to submit it
under this project's license, Apache-2.0.

DCO enforcement runs in CI: the `dco` workflow checks every commit in a pull request and fails
the check when one lacks a valid sign-off.

## Local development

You need macOS 14.2 or later and a Swift 6.0 toolchain from Xcode or the Command Line Tools.

```sh
task setup   # install the pinned tools through mise and the git hooks
swift build
swift test
task check   # every check, in parallel
```

`task --list` shows one task per check, named `check:<name>`. `task check` is the gate CI runs, except
`check:bundle`, `check:cask-audit`, `check:landing-e2e`, `check:docs-e2e`, `check:landing-image`, `check:docs-image` and
`check:chart-install`, which need Xcode, Homebrew, a browser or a container engine and run in CI only.
The commit checks read the commits of `origin/main..HEAD`, so fetch `origin/main` first. Text is American English.
A line with `spelling-ok: <reason>` or
`wording-ok: <reason>` in a comment is exempt from the spelling or wording check.

Tests use no audio hardware and no permission. New device or process code goes behind a protocol
and gets a fake. Changes to the Core Audio implementation need a run on a real Mac, see
"Verifying the prototype on a real Mac" in `AGENTS.md`.

## Building from source

- The landing page is in `apps/landing`. `task dev:landing` runs it, `task build:landing` builds it and
  `task image:landing` builds its container image. `task image:docs` builds the image of the documentation.
  `task release:sites-image NAME=landing` (or `NAME=docs`) builds an image for both platforms like a release and
  pushes nothing. It needs Docker with QEMU.
- The Helm chart of both sites is in `charts/audio-router`. `task check` lints it, runs its unit tests, validates
  the rendered manifests and compares its README with what helm-docs writes. `task check:chart-install` installs
  it into a throwaway k3s cluster and needs a container engine.
- Build and test with `swift build` and `swift test`. `task check` runs everything CI runs.
- Building from source needs the Command Line Tools only, Xcode is not required.
  - The sources use no SwiftUI macro such as `@State`, `@Entry` or `#Preview`.
    Their compiler plugins ship with Xcode only, so the Command Line Tools cannot build them.
  - `task check:swiftui-macros` checks that, and CI runs it.
  - Lines like `ld: warning: search path '/Library/Developer/CommandLineTools/Developer/Library/Frameworks' not found`
    are harmless. SwiftPM passes search paths that this Command Line Tools install does not have.
  - Creating the directories may silence them. This is optional and not verified:

    ```sh
    sudo mkdir -p /Library/Developer/CommandLineTools/Developer/Library/Frameworks \
      /Library/Developer/CommandLineTools/Developer/usr/lib
    ```

- Build the app bundle:
  - `task bundle` builds `dist/audio-router.app`, arm64, signed ad hoc with the hardened runtime.
  - With `SIGNING_IDENTITY="Developer ID Application: <name> (<team id>)"` it signs with that identity and a
    secure timestamp instead. `SIGNING_KEYCHAIN` names the keychain, `SIGNING_REQUIRED=true` forbids the ad hoc
    fallback. See `scripts/sign_app.py`.
  - `task bundle:verify` checks the plist, signature, hardened runtime, entitlements, architecture and that the
    prototype is absent. `VERIFY_SIGNATURE=developer-id` adds the Developer ID chain and the timestamp,
    `VERIFY_SIGNATURE=notarized` adds `spctl` and `stapler validate`. See `scripts/verify_signature.py`.
  - `task bundle:zip` writes `dist/audio-router-<version>-arm64.zip` and verifies the signature of the unzipped copy.
  - `task bundle:notarize` submits the zip with `notarytool` and staples the app. It needs the `APPLE_NOTARY_*`
    variables of `scripts/notarize.py`. Run `task bundle:zip` again afterwards.
  - `task check:signing-scripts` tests the signing scripts offline with fake tools.
- A local ad hoc build is not notarized. Gatekeeper is assumed to block it when it carries the quarantine flag,
  for example after a download. The ways to open it are on the docs page
  [Open a local build](docs/02.guides/2.open-a-local-build.md). Each way is not verified.
  A new ad hoc build may ask for the audio capture permission again. Not verified.
- The release workflow `app-release.yaml` signs, notarizes and staples the app on a published release.
  Then it attaches the zip and its `.sha256` file to the release.
  - The secrets and the variable it needs are listed in `AGENTS.md`.
  - Its `homebrew` job then pushes `Casks/audio-router.rb` to `ostendorf-cloud/homebrew-tap`.
    `scripts/render_cask.py` renders the cask, `scripts/publish_homebrew_cask.py` verifies the zip and pushes it.
  - To push the cask of a published release again, run `app-release.yaml` by hand on `main` with `cask-tag` set.
    The `verify-asset` job checks the asset of that tag first.
    A tag without a notarized asset, such as v0.1.0, fails the check and gets no cask.
  - `task check:cask-scripts` tests the cask scripts offline. `task check:cask-audit` runs `brew audit` and `brew style`.
    It taps a scratch tap, so only CI runs it.
- The release workflow `sites-release.yaml` publishes the signed images
  `ghcr.io/ostendorf-cloud/audio-router-landing:<version>` and `audio-router-docs:<version>` for amd64 and arm64
  and the chart `oci://ghcr.io/ostendorf-cloud/charts/audio-router` on a published release.
  To repeat it, run it by hand on `main` with `tag` set. Not verified until the first release ran it.
- Open questions and measurements: [prototype findings](docs/04.reference/4.prototype-findings.md).
- What the owner checks by hand before a release: [hardware checklist](docs/05.operations/1.hardware-checklist.md).
- Rules for contributors and agents: [AGENTS.md](AGENTS.md).

## Documentation

The user documentation is Markdown in `docs/`, English in `docs/` and German in `docs/de/`, with the same file names.
`apps/docs` builds it as a static site with duxt. A change that a user sees changes both languages.

```sh
task setup        # install the pinned tools, including Node and pnpm
task dev:docs     # serve the site with reload on http://127.0.0.1:3100
task build:docs   # write the static site to apps/docs/.output/public
task check        # includes the docs checks, check:docs-*
```

The site URL comes from `DOCS_SITE_URL` and defaults to `https://docs.audio-router.de`.
