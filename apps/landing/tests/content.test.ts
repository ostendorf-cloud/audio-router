// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { existsSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { requirements } from '../shared/install'
import { ogHeight, ogName, ogWidth } from '../shared/og'
import { screenshotHeight, screenshotModes, screenshotName, screenshotWidth } from '../shared/screenshot'
import { locales } from '../shared/settings'

const here = (path: string) => new URL(path, import.meta.url)
const read = (path: string) => readFileSync(here(path), 'utf8')

/** The README and the English getting started pages of docs/: the text the page of the product follows. */
function readmeText(): string {
  const pages = ['1.what-is-audio-router.md', '2.install.md', '3.first-route.md']
  return [read('../../../README.md'), ...pages.map((page) => read(`../../../docs/01.getting-started/${page}`))].join('\n')
}

type Messages = Record<string, unknown>
const messages = (locale: string) => JSON.parse(read(`../i18n/locales/${locale}.json`)) as Messages
const at = (data: Messages, path: string): string => {
  let value: unknown = data
  for (const part of path.split('.')) value = (value as Messages | undefined)?.[part]
  if (typeof value !== 'string') throw new Error(`the key ${path} is missing`)
  return value
}

/** The size of a PNG file, read from its header. */
function pngSize(path: string): { width: number; height: number } {
  const bytes = readFileSync(here(path))
  expect(bytes.subarray(1, 4).toString('latin1')).toBe('PNG')
  return { width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20) }
}

// The text of the page is the text of the README and the getting started pages of docs/. The marks
// "not verified" of the README stay on the page. Remove a mark here in the same pull request as in the README.
describe('the marks "not verified"', () => {
  const marked = ['install.homebrew.note', 'install.download.note', 'features.stored.text']

  for (const locale of locales) {
    it(`are on the page in ${locale}`, () => {
      for (const key of marked) {
        expect(at(messages(locale), key), `${locale} ${key}`).toMatch(/not verified|nicht verifiziert/i)
      }
    })
  }

  it('are in the README for the same claims', () => {
    const readme = readmeText()
    expect(readme).toContain('Not verified: an install from the tap')
    expect(readme).toContain('Start again after a login is not verified')
    expect(readme).toMatch(/drag `audio-router.app` to `\/Applications`\.\s+Expected: the app appears in `\/Applications`\. Not verified/)
  })
})

describe('the requirements', () => {
  it('are the ones of the README', () => {
    const readme = readmeText()
    expect(readme).toContain(`macOS ${requirements.macos} or later`)
    expect(readme).toContain(`tested on macOS ${requirements.testedOn} only`)
    expect(readme).toContain('arm64 only')
  })

  it('name macOS 14.2, Apple silicon and macOS 27 in both languages', () => {
    for (const locale of locales) {
      const text = at(messages(locale), 'install.requirements')
      expect(text, locale).toContain('14.2')
      expect(text, locale).toMatch(/Apple silicon|Apple Silicon/)
      expect(text, locale).toContain('macOS 27')
    }
  })
})

describe('the limits', () => {
  it('say what the README says, in both languages', () => {
    for (const locale of locales) {
      const data = messages(locale)
      for (const key of ['default', 'devices', 'gain', 'latency']) {
        expect(at(data, `how.limits.${key}`).length, `${locale} ${key}`).toBeGreaterThan(10)
      }
    }
  })
})

// The owner captures the screenshots on macOS 27: an agent has no display and no audio, and a
// mock-up is not allowed. These tests fail until the two files are on the branch.
describe('the screenshots of the menu', () => {
  for (const mode of screenshotModes) {
    it(`exist with the size of the markup: ${mode}`, () => {
      const path = `../public/screenshots/${screenshotName(mode)}`
      expect(existsSync(here(path)), `public/screenshots/${screenshotName(mode)} is missing`).toBe(true)
      expect(pngSize(path)).toEqual({ width: screenshotWidth, height: screenshotHeight })
    })
  }
})

describe('the pictures for link previews', () => {
  for (const locale of locales) {
    it(`exist with the size the platforms ask for: ${locale}`, () => {
      expect(pngSize(`../public/og/${ogName(locale)}`)).toEqual({ width: ogWidth, height: ogHeight })
    })
  }
})
