// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { version } from '../package.json'
import { homebrewCommand, installCommands, installMethods, isInstallMethod } from '../shared/install'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

/** The README and the English getting started pages of docs/: the text the page of the product follows. */
function readmeText(): string {
  const pages = ['1.what-is-audio-router.md', '2.install.md', '3.first-route.md']
  return [read('../../../README.md'), ...pages.map((page) => read(`../../../docs/01.getting-started/${page}`))].join('\n')
}

/** The lines of every `sh` block of the README, without the indent of a list. */
function shellLines(page: string): Set<string> {
  const lines = new Set<string>()
  for (const block of page.matchAll(/```sh\n([\s\S]*?)```/g)) {
    for (const line of (block[1] ?? '').split('\n')) if (line.trim() !== '') lines.add(line.trim())
  }
  return lines
}

describe('the ways to install on the page', () => {
  const readme = readmeText()
  const documented = shellLines(readme.replaceAll('<version>', version))

  it('are exactly Homebrew and the download', () => {
    expect([...installMethods]).toEqual(['homebrew', 'download'])
  })

  it('use the cask command of the README for Homebrew', () => {
    expect(homebrewCommand).toBe('brew install --cask ostendorf-cloud/tap/audio-router')
    expect(installCommands.homebrew).toEqual([homebrewCommand])
  })

  it('use only commands of the README', () => {
    for (const method of installMethods) {
      for (const line of installCommands[method]) expect(documented, line).toContain(line)
    }
  })

  it('carry a "not verified" note in both languages, as the README does', () => {
    expect(readme).toMatch(/Not verified: an install from the tap/)
    for (const locale of ['en-US', 'de-DE']) {
      const messages = JSON.parse(read(`../i18n/locales/${locale}.json`)) as {
        install: Record<string, { note: string }>
      }
      for (const method of installMethods) {
        expect(messages.install[method]?.note, `${locale} ${method}`).toMatch(/not verified|nicht verifiziert/i)
      }
    }
  })

  it('knows a method by its name only', () => {
    expect(isInstallMethod('homebrew')).toBe(true)
    expect(isInstallMethod('npm')).toBe(false)
    expect(isInstallMethod(undefined)).toBe(false)
  })
})
