// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { findVisitorCopy } from '../scripts/i18n-check-lib'

const port = Number(process.env.LANDING_E2E_PORT ?? 4281)

// release-me raises the version with each release, so the expected text is read from the same file as the page.
const { version } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')) as {
  version: string
}

const archive = `audio-router-${version}-arm64.zip`
const checksum = `${archive}.sha256`
const verifyCommand = `shasum -a 256 -c ${checksum}`

const locales = [
  {
    code: 'en-US',
    heading: 'One app. One channel pair.',
    docs: 'Documentation',
    language: /^Language/,
    theme: /^Theme/,
    other: { name: 'Deutsch', path: '/de-DE' },
    imprint: /Imprint/,
    privacy: /Privacy/,
    download: 'Download',
    versionText: `Current version: ${version}`,
    downloadFiles: `${archive} and ${checksum}`,
    downloadFolder: 'Save both files in the same folder',
  },
  {
    code: 'de-DE',
    heading: 'Eine App. Ein Kanalpaar.',
    docs: 'Dokumentation',
    language: /^Sprache/,
    theme: /^Darstellung/,
    other: { name: 'English', path: '/en-US' },
    imprint: /Impressum/,
    privacy: /Datenschutz/,
    download: 'Download',
    versionText: `Aktuelle Version: ${version}`,
    downloadFiles: `${archive} und ${checksum}`,
    downloadFolder: 'Speichere beide Dateien im selben Ordner',
  },
]

const modes = ['light', 'dark'] as const
const widths = [1440, 360]

// Both languages, both color modes and both widths have no accessibility finding.
for (const locale of locales) {
  for (const mode of modes) {
    for (const width of widths) {
      test(`${locale.code}, ${mode}, ${width} px: shows the headline and has no accessibility finding`, async ({
        page,
      }) => {
        await page.emulateMedia({ colorScheme: mode })
        await page.setViewportSize({ width, height: 900 })
        await page.goto(`/${locale.code}`)
        await expect(page.getByRole('heading', { level: 1 })).toHaveText(locale.heading)
        await expect(
          page.getByText('brew install --cask ostendorf-cloud/tap/audio-router').first(),
        ).toBeVisible()
        await expect(page.locator('html')).toHaveClass(mode === 'dark' ? /dark/ : /^(?!.*dark)/)
        await expect(page.getByText(locale.versionText)).toBeVisible()
        const result = await new AxeBuilder({ page }).analyze()
        expect(result.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([])
      })
    }
  }
}

for (const locale of locales) {
  test.describe(locale.code, () => {
    test('has the header in the order of the plan', async ({ page }) => {
      await page.goto(`/${locale.code}`)
      const header = page.getByRole('banner')
      const buttons = header.getByRole('button')
      await expect(header.getByRole('link', { name: locale.docs })).toHaveAttribute(
        'href',
        locale.code === 'en-US' ? 'https://docs.example.com' : 'https://docs.example.com/de-DE',
      )
      await expect(buttons.nth(0)).toHaveAccessibleName(locale.language)
      await expect(buttons.nth(1)).toHaveAccessibleName(locale.theme)
      await expect(header.getByRole('link', { name: /GitHub/ })).toHaveAttribute(
        'href',
        'https://github.com/example/audio-router',
      )
    })

    test('works the install switch by keyboard and keeps the command visible without clipping', async ({
      page,
    }) => {
      await page.goto(`/${locale.code}`)
      const tabs = page.getByRole('tablist')
      await expect(async () => {
        await tabs.getByRole('tab').first().focus()
        await page.keyboard.press('ArrowRight')
        await expect(tabs.getByRole('tab', { name: locale.download })).toHaveAttribute('aria-selected', 'true', {
          timeout: 1000,
        })
      }).toPass({ timeout: 15_000 })
      await expect(page.getByRole('tabpanel').getByRole('button')).toHaveCount(0)
      const panel = page.getByRole('tabpanel')
      const command = panel.getByText(verifyCommand, { exact: true })
      await expect(panel).toContainText(locale.downloadFiles)
      await expect(panel).toContainText(locale.downloadFolder)
      await expect(command).toHaveCount(1)
      await expect(command).toBeVisible()
      const hidden = await command.evaluate((node) => node.scrollWidth - node.clientWidth)
      expect(hidden).toBeLessThanOrEqual(1)
      await page.reload()
      await expect(tabs.getByRole('tab', { name: locale.download })).toHaveAttribute('aria-selected', 'true')
    })

    test('shows the requirements and the marks "not verified"', async ({ page }) => {
      await page.goto(`/${locale.code}`)
      await expect(page.getByText(/14\.2/).first()).toBeVisible()
      await expect(page.getByText(/macOS 27/).first()).toBeVisible()
      await expect(page.getByText(/not verified|nicht verifiziert/i).first()).toBeVisible()
    })

    test('links to the imprint and the privacy page when both are set', async ({ page }) => {
      await page.goto(`/${locale.code}`)
      const footer = page.getByRole('contentinfo')
      await expect(footer.getByRole('link', { name: locale.imprint })).toHaveAttribute(
        'href',
        'https://example.com/imprint',
      )
      await expect(footer.getByRole('link', { name: locale.privacy })).toHaveAttribute(
        'href',
        'https://example.com/privacy',
      )
    })

    test('switches the language, stays on the page and keeps the choice after a reload', async ({ page }) => {
      await page.goto(`/${locale.code}`)
      await expect(async () => {
        await page.getByRole('button', { name: locale.language }).click()
        await expect(page.getByRole('menuitemradio', { name: locale.other.name })).toBeVisible({ timeout: 1000 })
      }).toPass({ timeout: 15_000 })
      await page.getByRole('menuitemradio', { name: locale.other.name }).click()
      await expect(page).toHaveURL(new RegExp(`${locale.other.path}/?$`))
      await page.reload()
      await expect(page).toHaveURL(new RegExp(`${locale.other.path}/?$`))
      await page.goto('/')
      await page.waitForURL(new RegExp(`${locale.other.path}/?$`))
    })
  })
}

test('the color mode control switches to dark and keeps the choice', async ({ page }) => {
  await page.goto('/en-US')
  // The page is prerendered, so a click before the page has loaded opens nothing: try again until it does.
  await expect(async () => {
    await page.getByRole('button', { name: /^Theme/ }).click()
    await expect(page.getByRole('menuitemradio', { name: 'Dark' })).toBeVisible({ timeout: 1000 })
  }).toPass({ timeout: 15_000 })
  await page.getByRole('menuitemradio', { name: 'Dark' }).click()
  await expect(page.locator('html.dark')).toHaveCount(1)
  await page.reload()
  await expect(page.locator('html.dark')).toHaveCount(1)
  await expect(page.locator('html')).toHaveAttribute('data-theme-preference', 'dark')
  expect(await page.evaluate(() => localStorage.getItem('ui-color-mode'))).toBe('dark')
})

test('an unknown address answers 404 with the page of the site', async ({ page }) => {
  const response = await page.goto('/no-such-page')
  expect(response?.status()).toBe(404)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
})

test('asks no other origin for anything', async ({ page }) => {
  const origin = new URL(page.url() === 'about:blank' ? `http://127.0.0.1:${port}` : page.url()).origin
  const foreign: string[] = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (url.protocol.startsWith('http') && url.origin !== origin) foreign.push(request.url())
  })
  for (const code of ['en-US', 'de-DE']) {
    await page.goto(`/${code}`, { waitUntil: 'networkidle' })
  }
  expect(foreign).toEqual([])
})

// The menu and the settings window are drawn in the page: one picture each, named by its alt text, with the
// texts of the app inside, in both color modes and at both widths. The sideways scroll test below covers them.
const illustrations = {
  'en-US': {
    menu: /^Illustration of the Audio Router menu, not a screenshot/,
    settings: /^Illustration of the Audio Router settings window, not a screenshot/,
  },
  'de-DE': {
    menu: /^Illustration des Menüs von Audio Router, kein Screenshot/,
    settings: /^Illustration des Einstellungsfensters von Audio Router, kein Screenshot/,
  },
}
for (const locale of ['en-US', 'de-DE'] as const) {
  for (const mode of modes) {
    for (const width of widths) {
      test(`draws the menu and the settings window as illustrations: ${locale}, ${mode}, ${width} px`, async ({
        page,
      }) => {
        await page.emulateMedia({ colorScheme: mode })
        await page.setViewportSize({ width, height: 900 })
        await page.goto(`/${locale}`)
        const menu = page.getByRole('img', { name: illustrations[locale].menu })
        const settings = page.getByRole('img', { name: illustrations[locale].settings })
        await menu.scrollIntoViewIfNeeded()
        await expect(menu).toBeVisible()
        await expect(menu.getByText('Spotify: Running')).toBeVisible()
        await expect(menu.getByText('Quit Audio Router')).toBeVisible()
        await settings.scrollIntoViewIfNeeded()
        await expect(settings).toBeVisible()
        await expect(settings.getByText('Add route…')).toBeVisible()
        await expect(menu.locator('button, input, a, [tabindex]')).toHaveCount(0)
        await expect(settings.locator('button, input, a, [tabindex]')).toHaveCount(0)
      })
    }
  }
}

// No text may be cut off: a code block wraps its long lines, and the page never scrolls sideways.
for (const width of widths) {
  for (const locale of ['en-US', 'de-DE']) {
    test(`no code block hides text and the page does not scroll sideways at ${width} pixels in ${locale}`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(`/${locale}`)
      const blocks = await page.locator('pre').evaluateAll((nodes) =>
        nodes.map((node) => ({
          text: (node.textContent ?? '').slice(0, 30),
          hidden: node.scrollWidth - node.clientWidth,
        })),
      )
      expect(blocks.length).toBeGreaterThanOrEqual(2)
      expect(blocks.filter((block) => block.hidden > 1)).toEqual([])
      const sideways = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      expect(sideways).toBeLessThanOrEqual(0)
    })
  }
}

// Read the prerendered selectors before language detection can redirect the browser.
test.describe('visitor copy', () => {
  test.use({ javaScriptEnabled: false })
  for (const prefix of ['', '/en-US', '/de-DE']) {
    for (const suffix of ['', '/privacy', '/imprint']) {
      const path = prefix + suffix || '/'
      test(path, async ({ page }) => {
        await page.goto(path)
        const title = await page.title()
        const text = await page.locator('body').innerText()
        const attributes = await page.locator('[aria-label], [title], [alt], meta[content]').evaluateAll((nodes) =>
          nodes.flatMap((node) => ['aria-label', 'title', 'alt', 'content'].map((key) => node.getAttribute(key) ?? '')),
        )
        const copy = [title, text, ...attributes].join('\n')
        expect(copy).not.toContain('{product}')
        expect(findVisitorCopy({ name: path, messages: { copy } })).toEqual([])
        if (prefix || !suffix) {
          expect(title).toContain('Audio Router')
          expect(text).toContain('Audio Router')
        } else {
          await expect(page.getByRole('heading', { level: 1 })).toHaveText(title)
        }
        if (prefix) {
          await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', /Audio Router/)
          await expect(page.getByRole('link', { name: /^Audio Router, / })).toBeVisible()
        }
      })
    }
  }
})

const clipboardCases = [
  {
    locale: 'en-US',
    label: 'Copy the command: Homebrew',
    copied: 'Copied',
    recovery: 'Could not copy the command. Select it and copy it manually.',
  },
  {
    locale: 'de-DE',
    label: 'Befehl kopieren: Homebrew',
    copied: 'Kopiert',
    recovery: 'Der Befehl wurde nicht kopiert. Markiere ihn und kopiere ihn von Hand.',
  },
]

for (const { locale, label, copied, recovery } of clipboardCases) {
  test(`explains how to recover from a blocked clipboard write in ${locale}`, async ({ page }) => {
    await page.addInitScript(() => {
      let writes = 0
      Object.defineProperty(navigator.clipboard, 'writeText', {
        value: async () => {
          if (++writes === 2) throw new DOMException('Clipboard blocked', 'NotAllowedError')
        },
      })
    })
    await page.emulateMedia({ colorScheme: 'dark' })
    await page.setViewportSize({ width: 320, height: 680 })
    await page.goto(`/${locale}`, { waitUntil: 'networkidle' })
    const copy = page.getByRole('button', { name: label }).first()
    const status = copy.locator('..').getByRole('status')
    await copy.focus()
    await page.keyboard.press('Enter')
    await expect(status).toHaveText(copied)
    await page.keyboard.press('Enter')
    await expect(status).toHaveText(recovery)
    await expect(status).toBeVisible()
    await expect(copy).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(status).toHaveText(copied)
    await expect(copy).toBeFocused()
  })
}

test.describe('visiting without JavaScript', () => {
  test.use({ javaScriptEnabled: false })

  test('an unknown address still offers a way back', async ({ page }) => {
    const response = await page.goto('/missing-page')
    expect(response?.status()).toBe(404)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('This page does not exist')
    await expect(page.getByRole('main').getByRole('link', { name: 'Go to the start page' })).toBeVisible()
  })

  for (const locale of locales) {
    test(`shows the download instructions and release link in ${locale.code}`, async ({ page }) => {
      await page.goto(`/${locale.code}`)
      await expect(page.getByText('brew install --cask ostendorf-cloud/tap/audio-router').first()).toBeVisible()
      const instructions = page.locator('noscript')
      await expect(instructions).toBeVisible()
      const text = await instructions.textContent()
      expect(text).toContain(verifyCommand)
      expect(text).toContain(locale.downloadFiles)
      expect(text).toContain(locale.downloadFolder)
      await expect(page.getByRole('link', { name: /releases auf github|releases on github/i })).toHaveAttribute(
        'href', 'https://github.com/example/audio-router/releases',
      )
    })
  }
})

test('the language chooser has a share image before any script runs', async ({ request }) => {
  const response = await request.get('/')
  const html = await response.text()
  const image = /<meta property="og:image" content="([^"]+)">/.exec(html)?.[1]
  expect(image).toBeDefined()
  expect((await request.get(image!)).headers()['content-type']).toContain('image/png')
})
