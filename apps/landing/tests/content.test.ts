// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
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

describe('release verification notes', () => {
  it.each(locales)('stay out of the landing copy in %s', (locale) => {
    expect(read(`../i18n/locales/${locale}.json`)).not.toMatch(/not verified|nicht verifiziert|macOS 27/i)
  })

  it('remain in the README and getting started docs', () => {
    const readme = readmeText()
    expect(readme).toContain('Not verified: an install from the tap')
    expect(readme).toContain('Start again after a login is not verified')
    expect(readme).toMatch(/without a Gatekeeper warning is not verified/)
    expect(readme).toMatch(/drag `audio-router.app` to `\/Applications`\.\s+Expected: the app appears in `\/Applications`\. Not verified/)
  })
})

describe('the facts of the release', () => {
  const flat = (text: string) => text.replace(/\s+/g, ' ')

  it('describes the cask without pinning its version in visitor copy', () => {
    const installPage = flat(read('../../../docs/01.getting-started/2.install.md'))
    expect(installPage).toContain('The cask installs the release ZIP')
    expect(installPage).toContain('Version 0.1.0 is ad hoc signed and not notarized, so macOS warns')
    expect(installPage).not.toContain('cask of version')
    for (const locale of locales) {
      expect(at(messages(locale), 'install.homebrew.note')).not.toMatch(/\d+\.\d+\.\d+/)
    }
  })

  it('shows the version of the chart and of the package', () => {
    const { version } = JSON.parse(read('../package.json')) as { version: string }
    const chart = read('../../../charts/audio-router/Chart.yaml')
    expect(chart).toMatch(new RegExp(`^appVersion: "${version}"$`, 'm'))
    expect(chart).toMatch(new RegExp(`^version: ${version}$`, 'm'))
  })
})

describe('the color tokens', () => {
  /** The tokens of a block, without those of the mark, which only the page has. */
  function tokens(path: string, selector: string): Record<string, string> {
    const block = new RegExp(`^${selector.replace('.', '\\.')} \\{\n([\\s\\S]*?)^\\}`, 'm').exec(read(path))?.[1] ?? ''
    const found = [...block.matchAll(/^\s*(--[\w-]+):\s*([^;]+);/gm)]
      .filter(([, name]) => !/^--brand-/.test(name!))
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
    expect(readme).toContain('arm64 only')
  })

  it('name macOS 14.2 and Apple silicon in both languages', () => {
    for (const locale of locales) {
      const text = at(messages(locale), 'install.requirements')
      expect(text, locale).toContain('14.2')
      expect(text, locale).toMatch(/Apple silicon|Apple Silicon/)
    }
  })
})

it('uses the display name for the brand and page title', () => {
  for (const locale of locales) {
    expect(at(messages(locale), 'app.name')).toBe('Audio Router')
    expect(at(messages(locale), 'meta.title')).toMatch(/^Audio Router:/)
  }
})

describe('the pictures for link previews', () => {
  for (const locale of locales) {
    it(`exist with the size the platforms ask for: ${locale}`, () => {
      expect(pngSize(`../public/og/${ogName(locale)}`)).toEqual({ width: ogWidth, height: ogHeight })
    })
  }
})
