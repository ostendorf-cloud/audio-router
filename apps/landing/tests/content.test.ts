// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { appText, deviceName, demoRoutes, floorDBFS, settingsWindowTitle } from '../shared/interface'
import { product } from '../shared/product'
import { requirements } from '../shared/install'
import { ogHeight, ogName, ogWidth } from '../shared/og'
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
  return value.replaceAll('{product}', product)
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
    expect(readme).toMatch(/not verified until\s+the first notarized release ran/)
    expect(readme).toMatch(/drag `audio-router.app` to `\/Applications`\.\s+Expected: the app appears in `\/Applications`\. Not verified/)
  })
})

describe('the facts of the release', () => {
  const flat = (text: string) => text.replace(/\s+/g, ' ')

  it('are the same in the README, the install pages and the page', () => {
    for (const path of ['../../../README.md', '../../../docs/01.getting-started/2.install.md']) {
      const text = flat(read(path))
      expect(text, path).toContain('cask of version 0.1.0')
      expect(text, path).toContain('Version 0.1.0 is ad hoc signed and not notarized, so macOS warns')
      expect(text, path).not.toMatch(/first cask/i)
    }
    expect(flat(read('../../../docs/de/01.getting-started/2.install.md'))).toContain('das Cask der Version 0.1.0')
    expect(at(messages('en-US'), 'install.homebrew.note')).toContain('cask of version 0.1.0')
    expect(at(messages('de-DE'), 'install.homebrew.note')).toContain('das Cask der Version 0.1.0')
  })

  it('shows the version of the chart and of the package', () => {
    const { version } = JSON.parse(read('../package.json')) as { version: string }
    const chart = read('../../../charts/audio-router/Chart.yaml')
    expect(chart).toMatch(new RegExp(`^appVersion: "${version}"$`, 'm'))
    expect(chart).toMatch(new RegExp(`^version: ${version}$`, 'm'))
  })
})

describe('the color tokens', () => {
  /** The tokens of a block, without those of the illustration and the mark, which only the page has. */
  function tokens(path: string, selector: string): Record<string, string> {
    const block = new RegExp(`^${selector.replace('.', '\\.')} \\{\n([\\s\\S]*?)^\\}`, 'm').exec(read(path))?.[1] ?? ''
    const found = [...block.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)]
      .filter(([, name]) => !/^--(menu|brand)/.test(name!))
      .map(([, name, value]) => [name!, value!])
    return Object.fromEntries(found)
  }

  it.each([':root', '.dark'])('are the same on the landing page and in the docs: %s', (selector) => {
    const landing = tokens('../app/assets/css/landing.css', selector)
    expect(Object.keys(landing).length).toBeGreaterThan(20)
    expect(tokens('../../docs/app/assets/css/main.css', selector)).toEqual(landing)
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

/** The Swift files of the app and its testable part, with `\u{2026}` written as the character. */
function swiftSource(): string {
  const directories = ['../../../Sources/AudioRouterApp', '../../../Sources/AudioRouterAppCore']
  return directories
    .flatMap((directory) =>
      readdirSync(here(`${directory}/`))
        .filter((file) => file.endsWith('.swift'))
        .map((file) => read(`${directory}/${file}`)),
    )
    .join('\n')
    .replaceAll('\\(appDisplayName)', product)
    .replaceAll('\\u{2026}', '…')
}

// The menu and the settings window are drawn in the page, not shown as image files: an agent has no display
// and no audio. The drawing says what the app says, so each fixed text must be in the Swift files.
describe('the illustration of the interface', () => {
  it('uses the display name for the brand and page title', () => {
    for (const locale of locales) {
      expect(at(messages(locale), 'app.name')).toBe('Audio Router')
      expect(at(messages(locale), 'meta.title')).toMatch(/^Audio Router:/)
    }
  })

  it('spells only texts that the Swift files of the app contain', () => {
    const source = swiftSource()
    // The shortcuts are the keyboardShortcut calls of ShellMenu.swift, and the window title is the CFBundleName.
    const drawn = Object.entries(appText).filter(([key]) => !key.endsWith('Shortcut'))
    for (const [key, text] of drawn) {
      expect(source, `${key}: "${text}" is not in the Swift files`).toContain(JSON.stringify(text).slice(1, -1))
    }
    expect(source).toContain('.keyboardShortcut(",")')
    expect(source).toContain('.keyboardShortcut("q")')
    const plist = read('../../../Resources/Info.plist.template')
    expect(plist).toMatch(/<key>CFBundleName<\/key>\s*<string>Audio Router<\/string>/)
    expect(plist).toMatch(/<key>CFBundleDisplayName<\/key>\s*<string>Audio Router<\/string>/)
    expect(source).toContain('LabeledContent(appDisplayName,')
    expect(appText.quit).toBe('Quit Audio Router')
    expect(appText.appName).toBe('Audio Router')
    expect(settingsWindowTitle).toBe('Audio Router Settings')
  })

  it('shows three running routes on distinct channel pairs, with levels in range', () => {
    expect(deviceName).toBe('Audio Interface')
    expect(demoRoutes).toHaveLength(3)
    expect(new Set(demoRoutes.map((route) => route.name)).size).toBe(3)
    const channels = demoRoutes.flatMap((route) => [route.firstChannel, route.firstChannel + 1])
    expect(new Set(channels).size).toBe(channels.length)
    for (const route of demoRoutes) {
      expect(route.peakDBFS, route.name).toBeGreaterThan(floorDBFS)
      expect(route.peakDBFS, route.name).toBeLessThan(0)
      expect(route.rmsDBFS, route.name).toBeGreaterThan(floorDBFS)
      expect(route.rmsDBFS, route.name).toBeLessThan(route.peakDBFS)
    }
  })

  it('holds no device ID, serial number or error text', () => {
    const strings = [deviceName, ...demoRoutes.flatMap((route) => [route.name, route.bundleID])]
    for (const text of strings) {
      expect(text).not.toMatch(/[0-9a-f]{8,}/i)
      expect(text).not.toMatch(/^\d+$/)
      expect(text).not.toMatch(/AppleUSB|_UID|serial/i)
    }
  })

  it('has an alt text in both languages that calls it an illustration', () => {
    for (const locale of locales) {
      const mark = locale === 'en-US' ? 'not a screenshot' : 'kein Screenshot'
      for (const picture of ['menu', 'settings']) {
        const alt = at(messages(locale), `illustration.${picture}.alt`)
        expect(alt, `${locale} ${picture}`).toContain('Illustration')
        expect(alt, `${locale} ${picture}`).toContain(mark)
      }
    }
  })

  it('has no image file of the interface', () => {
    expect(existsSync(here('../public/screenshots'))).toBe(false)
    const walk = (directory: string): string[] =>
      readdirSync(here(`${directory}/`), { withFileTypes: true }).flatMap((entry) =>
        entry.isDirectory() ? walk(`${directory}/${entry.name}`) : [`${directory}/${entry.name}`],
      )
    for (const file of walk('../app').filter((name) => /\.(vue|ts|css)$/.test(name))) {
      expect(read(file), file).not.toMatch(/\.png/)
    }
  })
})

describe('the pictures for link previews', () => {
  for (const locale of locales) {
    it(`exist with the size the platforms ask for: ${locale}`, () => {
      expect(pngSize(`../public/og/${ogName(locale)}`)).toEqual({ width: ogWidth, height: ogHeight })
    })
  }
})
