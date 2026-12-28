# Security Policy

## Supported versions

The first release of Audio Router was v0.1.0. It has no LTS branches. Only the latest release gets security fixes.

## Scope

The menu bar app taps the audio of other apps through Core Audio and plays it on another output device.
`audio-router-proto`, the command line diagnostic tool, is not released. A finding in it counts when the same
code is in the app. These areas are in scope:

- The audio tap and the aggregate device it creates, including what they expose to other processes.
- The system audio capture permission, including its usage string and any way around the permission prompt.
- Teardown: any exit path that leaves a tap or an aggregate device behind, or leaves an app muted.
- Input handling of bundle identifiers, device identifiers and the stored routes of the app.
- The release path: the signature, the notarization and the cask that installs the app.
- The landing page and the documentation site, their container images and the Helm chart `charts/audio-router`.

## Reporting a vulnerability

The preferred channel is GitHub's private vulnerability reporting, the "Report a vulnerability"
button under this repository's Security tab, where enabled.

When private reporting is unavailable or unsuitable, report to `security@ostendorf.cloud`.

Do not open a public issue for a vulnerability that is not yet patched.

## What to expect

- An acknowledgment of the report.
- No public issue opened before a fix is available.
- Credit in the fix's changelog entry once resolved, if you want to be credited.
