# Contributing

Thank you for considering a contribution to audio-router.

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
`check:bundle` and `check:cask-audit`, which need Xcode and Homebrew and run in CI only. The commit checks read the
commits of `origin/main..HEAD`, so fetch `origin/main` first. Text is American English. A line with
`spelling-ok: <reason>` or `wording-ok: <reason>` in a comment is exempt from the spelling or wording check.

Tests use no audio hardware and no permission. New device or process code goes behind a protocol
and gets a fake. Changes to the Core Audio implementation need a run on a real Mac, see
"Verifying the prototype on a real Mac" in `AGENTS.md`.
