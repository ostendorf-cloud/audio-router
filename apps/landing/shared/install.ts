// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

// The ways to install audio-router, as the page shows them. The commands are the ones of the
// Install section of README.md. A test keeps the two equal: tests/install.test.ts. The words around
// a command are in the message files. Every method carries a "Not verified" note, as the README does.

export const installMethods = ['homebrew', 'download'] as const
export type InstallMethod = (typeof installMethods)[number]
export const defaultInstallMethod: InstallMethod = 'homebrew'

/** The key of the stored choice in the browser. */
export const installStorageKey = 'audio_router_install'

/** The cask command. It is also the command of the closing call to action. */
export const homebrewCommand = 'brew install --cask ostendorf-cloud/tap/audio-router'

export const installCommands: Record<InstallMethod, string[]> = {
  homebrew: [homebrewCommand],
  download: ['shasum -a 256 -c audio-router-<version>-arm64.zip.sha256'],
}

/** The requirements of the app: shown under the switch. */
export const requirements = {
  macos: '14.2',
  architecture: 'arm64',
  testedOn: '27',
} as const

export function isInstallMethod(value: unknown): value is InstallMethod {
  return typeof value === 'string' && (installMethods as readonly string[]).includes(value)
}
