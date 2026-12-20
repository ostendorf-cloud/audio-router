<div align="center">

<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/wordmark-dark.svg">
    <img src=".github/assets/wordmark.svg" alt="audio-router" height="48">
  </picture>
</h1>

**Route the audio of single macOS apps to channel pairs of any output device.**

[![Release](https://img.shields.io/github/v/release/ostendorf-cloud/audio-router?style=flat-square&labelColor=24292f&color=00656e)](https://github.com/ostendorf-cloud/audio-router/releases/latest)
[![License](https://img.shields.io/badge/license-Apache--2.0-00656e?style=flat-square&labelColor=24292f&color=00656e)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/ostendorf-cloud/audio-router/check.yaml?label=CI&style=flat-square&labelColor=24292f)](https://github.com/ostendorf-cloud/audio-router/actions/workflows/check.yaml)
[![Scorecard](https://img.shields.io/ossf-scorecard/github.com/ostendorf-cloud/audio-router?label=scorecard&style=flat-square&labelColor=24292f&color=00656e)](https://scorecard.dev/viewer/?uri=github.com/ostendorf-cloud/audio-router)

**[📚 Documentation](https://github.com/ostendorf-cloud/audio-router/tree/main/docs)** · [Releases](https://github.com/ostendorf-cloud/audio-router/releases)

</div>

---

## ✨ What it is

audio-router is a menu bar app for macOS. A route sends one app to one stereo channel pair of an output device, for
example channels 3 and 4 of a mixer. While the route runs, the app is silent on its normal output.

macOS has one system output, and many apps have no output device setting of their own. Loopback is closed source,
paid and tied to a virtual driver. BlackHole offers virtual devices only, with no per app routing, and needs a driver
install. audio-router needs no driver: it taps the audio of the app and plays it on the channel pair.

Where audio-router stops: it has no cross device routing, no device input as a source and no gain per route.

## 📦 Install

- You need an Apple silicon Mac with macOS 14.2 or later. The app is tested on macOS 27 only.
- With Homebrew:

  ```sh
  brew install --cask ostendorf-cloud/tap/audio-router
  ```

  Not verified: an install from the tap. The first cask reaches the tap with the first release after this change.

- Without Homebrew, download `audio-router-<version>-arm64.zip` from the
  [GitHub release](https://github.com/ostendorf-cloud/audio-router/releases), unzip it and drag `audio-router.app` to
  `/Applications`.

## 🚀 Quick start

1. Open audio-router. Its symbol appears in the menu bar.
2. Choose Settings, then Add route.
3. Choose the app, the destination device with a channel pair and the source pair of the app, then Save.
4. Set the destination device as the system default output.
5. Allow audio capture when macOS asks. The menu bar icon shows Running.

## 📚 Documentation

The [documentation](https://github.com/ostendorf-cloud/audio-router/tree/main/docs) is in English and German:

- [Getting started](https://github.com/ostendorf-cloud/audio-router/tree/main/docs/01.getting-started): what it does,
  install, first route.
- [Guides](https://github.com/ostendorf-cloud/audio-router/tree/main/docs/02.guides): start at login, open a local
  build, uninstall, diagnose a route.
- [Concepts](https://github.com/ostendorf-cloud/audio-router/tree/main/docs/03.concepts): routes and the default
  output.
- [Reference](https://github.com/ostendorf-cloud/audio-router/tree/main/docs/04.reference): menu and Settings, limits,
  `audio-router-proto`, prototype findings.
- [Operations](https://github.com/ostendorf-cloud/audio-router/tree/main/docs/05.operations): the hardware checklist,
  verify a download.

## 🤝 Contributing

Building from source, the checks and the release workflow are in [CONTRIBUTING.md](CONTRIBUTING.md).

## 🔒 Security

Report a vulnerability as described in [SECURITY.md](SECURITY.md).

## 📄 License

Apache-2.0, see [LICENSE](LICENSE).
