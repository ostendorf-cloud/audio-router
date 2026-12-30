// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { expect, test, type Page } from '@playwright/test'

// The layer mixes the languages only sometimes, so each test switches back and forth several times.
const ROUNDS = 4
const pages = ['getting-started/install', 'guides/uninstall', 'reference/limits']
const german = (path: string) => `de-DE/${path}`

// The texts and links of the sidebar, the breadcrumb and the links to the previous and next page.
async function navigation(page: Page) {
  const read = (selector: string) =>
    page.locator(selector).evaluateAll((links) =>
      links.map((link) => `${link.textContent?.trim()} ${link.getAttribute('href')}`),
    )
  return {
    sidebar: await read('nav[data-duxt-sidebar] a:not([target])'),
    breadcrumb: await read('nav[data-slot="breadcrumb"] :is(a, [aria-current="page"])'),
    neighbors: await read('main nav[aria-label] > a'),
  }
}

async function freshNavigation(page: Page, path: string) {
  await page.goto(path)
  await page.waitForLoadState('networkidle')
  const result = await navigation(page)
  for (const part of Object.values(result)) expect(part.length).toBeGreaterThan(0)
  return result
}

// The page is loaded again after a switch, and a click before it is hydrated does nothing, so the
// menu is opened until it shows its entries.
async function switchTo(page: Page, language: 'English' | 'Deutsch') {
  const entry = page.getByRole('menuitem', { name: language })
  await expect(async () => {
    await page.locator('header').getByRole('button', { name: /^(Change language|Sprache wechseln)$/ }).click()
    await expect(entry).toBeVisible({ timeout: 1_000 })
  }).toPass({ timeout: 10_000 })
  await entry.click()
}

for (const path of pages) {
  test(`the navigation follows the language on ${path}`, async ({ page, baseURL }) => {
    const inGerman = await freshNavigation(page, german(path))
    const inEnglish = await freshNavigation(page, path)
    expect(inGerman).not.toEqual(inEnglish)

    for (let round = 0; round < ROUNDS; round++) {
      await switchTo(page, 'Deutsch')
      await expect(page).toHaveURL(`${baseURL}${german(path)}`)
      await expect.poll(() => navigation(page)).toEqual(inGerman)
      await switchTo(page, 'English')
      await expect(page).toHaveURL(`${baseURL}${path}`)
      await expect.poll(() => navigation(page)).toEqual(inEnglish)
    }
  })
}

test('an address with the prefix of the default language leads to the one without', async ({ page, baseURL }) => {
  await page.goto('en-US/getting-started/install?a=1#content')
  await expect(page).toHaveURL(`${baseURL}getting-started/install?a=1#content`)
  await page.goto('en-US')
  await expect(page).toHaveURL(`${baseURL}getting-started/what-is-audio-router`)
  await page.goto('en-US/getting-started/install')
  await expect(page).toHaveURL(`${baseURL}getting-started/install`)
  await page.waitForLoadState('networkidle')
  await switchTo(page, 'Deutsch')
  await expect(page).toHaveURL(`${baseURL}de-DE/getting-started/install`)
  await expect(page.locator('h1')).toBeVisible()
})

test('a prefixed address never leads to another host', async ({ page, baseURL }) => {
  await page.goto('en-US//example.com/x')
  await expect(page).toHaveURL(`${baseURL}example.com/x`)
})

test('back returns to the page in the language before the switch', async ({ page, baseURL }) => {
  await page.goto('getting-started/install')
  await page.waitForLoadState('networkidle')
  await switchTo(page, 'Deutsch')
  await expect(page).toHaveURL(`${baseURL}de-DE/getting-started/install`)
  await page.goBack()
  await expect(page).toHaveURL(`${baseURL}getting-started/install`)
  await expect(page.locator('html')).toHaveAttribute('lang', 'en-US')
})

test.describe('visiting documentation without JavaScript', () => {
  test.use({ javaScriptEnabled: false })

  for (const [entry, firstPage] of [
    ['./', 'getting-started/what-is-audio-router'],
    ['de-DE/', 'de-DE/getting-started/what-is-audio-router'],
    ['guides/', 'guides/start-at-login'],
    ['de-DE/guides/', 'de-DE/guides/start-at-login'],
  ] as const) {
    test(`opens the first page from ${entry}`, async ({ page, baseURL }) => {
      await page.goto(entry)
      await expect(page).toHaveURL(new RegExp(`^${baseURL}${firstPage}/?$`))
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    })
  }

  test('all install commands fit on a narrow screen', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 900 })
    for (const path of ['getting-started/install', 'de-DE/getting-started/install']) {
      await page.goto(path)
      const commands = page.getByRole('main').locator('pre')
      await expect(commands).toHaveCount(2)
      const hidden = await commands.evaluateAll((blocks) =>
        blocks.map((block) => block.scrollWidth - block.clientWidth),
      )
      expect(hidden).toEqual([0, 0])
    }
  })
})

test('the section entry keeps its query and fragment', async ({ page, baseURL }) => {
  await page.goto('guides/?source=docs#content')
  await expect(page).toHaveURL(`${baseURL}guides/start-at-login?source=docs#content`)
})
