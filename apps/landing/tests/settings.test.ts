// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { docsLink, normalizeUrl, pageUrl, readSettings, variables } from '../shared/settings'

describe('readSettings', () => {
  it('has the public addresses as defaults, and no legal link', () => {
    expect(readSettings({})).toEqual({
      siteUrl: 'https://audio-router.de',
      docsUrl: 'https://docs.audio-router.de',
      repositoryUrl: 'https://github.com/ostendorf-cloud/audio-router',
      imprintUrl: '',
      privacyUrl: '',
      docsSitemap: '',
      basePath: '',
    })
  })

  it('takes every address from its variable and drops a trailing slash', () => {
    const settings = readSettings({
      [variables.siteUrl]: 'https://example.com/',
      [variables.docsUrl]: 'https://docs.example.com/',
      [variables.repositoryUrl]: 'https://git.example.com/org/audio-router///',
      [variables.imprintUrl]: 'https://example.com/imprint/',
      [variables.privacyUrl]: 'https://example.com/privacy',
    })
    expect(settings).toMatchObject({
      siteUrl: 'https://example.com',
      docsUrl: 'https://docs.example.com',
      repositoryUrl: 'https://git.example.com/org/audio-router',
      imprintUrl: 'https://example.com/imprint',
      privacyUrl: 'https://example.com/privacy',
    })
  })

  it('treats an empty variable as unset, so an empty legal address gives no link', () => {
    const settings = readSettings({ [variables.imprintUrl]: '  ', [variables.privacyUrl]: '' })
    expect(settings.imprintUrl).toBe('')
    expect(settings.privacyUrl).toBe('')
  })

  it('refuses a value that is no http address and names the variable', () => {
    expect(() => readSettings({ [variables.siteUrl]: 'example.com' })).toThrow(/LANDING_SITE_URL/)
    expect(() => readSettings({ [variables.repositoryUrl]: 'ftp://example.com' })).toThrow(/http/)
    expect(() => readSettings({ [variables.imprintUrl]: 'imprint' })).toThrow(/IMPRINT_URL/)
    expect(() => readSettings({ [variables.privacyUrl]: 'javascript:alert(1)' })).toThrow(/PRIVACY_URL/)
  })
})

describe('normalizeUrl', () => {
  it('refuses a query and a fragment', () => {
    expect(() => normalizeUrl('X', 'https://example.com/?a=1')).toThrow(/query/)
    expect(() => normalizeUrl('X', 'https://example.com/#a')).toThrow(/fragment/)
  })
})

describe('docsLink', () => {
  it('is the documentation in the language of the page', () => {
    expect(docsLink(readSettings({}), 'en-US')).toBe('https://docs.audio-router.de')
    expect(docsLink(readSettings({}), 'de-DE')).toBe('https://docs.audio-router.de/de-DE')
  })

  it('has no link without an address', () => {
    expect(docsLink({ ...readSettings({}), docsUrl: '' }, 'en-US')).toBeNull()
  })

  it('keeps the sitemap of the documentation as it is, and empty by default', () => {
    expect(readSettings({}).docsSitemap).toBe('')
    expect(readSettings({ [variables.docsSitemap]: 'https://__ss_docs_sitemap__.invalid' }).docsSitemap).toBe(
      'https://__ss_docs_sitemap__.invalid',
    )
  })
})

describe('pageUrl', () => {
  it('puts the locale into the address of the page', () => {
    expect(pageUrl(readSettings({}), 'de-DE', '/imprint')).toBe('https://audio-router.de/de-DE/imprint')
  })
})
