// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { version } from '../package.json'

export const installMethods = ['homebrew', 'download'] as const
export type InstallMethod = (typeof installMethods)[number]
export const defaultInstallMethod: InstallMethod = 'homebrew'

/** The key of the stored choice in the browser. */
export const installStorageKey = 'audio_router_install'

/** The cask command. It is also the command of the closing call to action. */
export const homebrewCommand = 'brew install --cask ostendorf-cloud/tap/audio-router'

export const downloadArchive = `audio-router-${version}-arm64.zip`
export const downloadChecksum = `${downloadArchive}.sha256`

export const installCommands: Record<InstallMethod, string[]> = {
  homebrew: [homebrewCommand],
  download: [`shasum -a 256 -c ${downloadChecksum}`],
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
