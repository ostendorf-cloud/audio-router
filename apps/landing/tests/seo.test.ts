// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { buildHead, robotsTxt, sitemapXml, structuredData } from '../shared/seo'
import { readSettings } from '../shared/settings'

const settings = readSettings({ LANDING_SITE_URL: 'https://example.com' })
const input = { settings, locale: 'de-DE', title: 'Titel', description: 'Beschreibung' }

describe('buildHead', () => {
  it('names the canonical address of the locale', () => {
    const { link } = buildHead(input)
    expect(link).toContainEqual({ rel: 'canonical', href: 'https://example.com/de-DE' })
  })

  it('lists every language and a default as alternates', () => {
    const { link } = buildHead(input)
    expect(link.filter((item) => item.rel === 'alternate')).toEqual([
      { rel: 'alternate', hreflang: 'en-US', href: 'https://example.com/en-US' },
      { rel: 'alternate', hreflang: 'de-DE', href: 'https://example.com/de-DE' },
      { rel: 'alternate', hreflang: 'x-default', href: 'https://example.com/en-US' },
    ])
  })

  it('sets the language, the title and the Open Graph tags', () => {
    const head = buildHead(input)
    expect(head.htmlAttrs).toEqual({ lang: 'de-DE' })
    expect(head.meta).toContainEqual({ property: 'og:site_name', content: 'Audio Router' })
    expect(head.title).toBe('Titel')
    expect(head.meta).toContainEqual({ name: 'description', content: 'Beschreibung' })
    expect(head.meta).toContainEqual({ property: 'og:locale', content: 'de_DE' })
    expect(head.meta).toContainEqual({ property: 'og:locale:alternate', content: 'en_US' })
    expect(head.meta).toContainEqual({ property: 'og:url', content: 'https://example.com/de-DE' })
  })

  it('adds the picture of the preview only when there is one', () => {
    expect(buildHead(input).meta.some((item) => 'property' in item && item.property === 'og:image')).toBe(
      false,
    )
    const withImage = buildHead({
      ...input,
      image: { url: 'https://example.com/a.webp', width: 1280, height: 800, alt: 'Alt' },
    })
    expect(withImage.meta).toContainEqual({ property: 'og:image', content: 'https://example.com/a.webp' })
    expect(withImage.meta).toContainEqual({ name: 'twitter:card', content: 'summary_large_image' })
  })
})

describe('structured data', () => {
  const image = { url: 'https://example.com/og/og-de-DE.png', width: 1200, height: 630, alt: 'Alt' }

  it('is one data block with the site and the software, with absolute addresses', () => {
    const { script } = buildHead({ ...input, image })
    expect(script).toHaveLength(1)
    expect(script[0]!.type).toBe('application/ld+json')
    const data = JSON.parse(script[0]!.innerHTML)
    expect(data['@context']).toBe('https://schema.org')
    const [site, software] = data['@graph']
    expect(site).toMatchObject({
      '@type': 'WebSite',
      url: 'https://example.com/de-DE',
      inLanguage: 'de-DE',
    })
    expect(software).toMatchObject({
      '@type': 'SoftwareApplication',
      name: 'Audio Router',
      description: 'Beschreibung',
      url: 'https://example.com/de-DE',
      image: image.url,
    })
  })

  it('has one identifier for each language, so two languages are no one entity with two addresses', () => {
    const ids = (locale: string) =>
      (JSON.parse(structuredData({ ...input, locale }))['@graph'] as { '@id': string; url: string }[]).map(
        (item) => [item['@id'], item.url],
      )
    const [english, german] = [ids('en-US'), ids('de-DE')]
    for (const [index, [id, url]] of english.entries()) {
      expect(id).toContain(url)
      expect(german[index]![0]).not.toBe(id)
    }
  })

  it('names no organization, no price and no rating', () => {
    expect(structuredData(input)).not.toMatch(/Organization|aggregateRating|review|offers|price/i)
  })

  it('says only what is true about the software', () => {
    const [, software] = JSON.parse(structuredData(input))['@graph']
    expect(software).toMatchObject({
      '@type': 'SoftwareApplication',
      operatingSystem: 'macOS 14.2+',
      license: 'https://www.apache.org/licenses/LICENSE-2.0',
      codeRepository: 'https://github.com/ostendorf-cloud/audio-router',
    })
    expect(software.applicationCategory).toBeTypeOf('string')
  })

  it('follows the base path of the site', () => {
    const below = readSettings({ LANDING_SITE_URL: 'https://example.com/site' })
    expect(structuredData({ ...input, settings: below })).toContain('"url":"https://example.com/site/de-DE"')
  })

  it('cannot end the script element', () => {
    const text = structuredData({ ...input, description: 'a </script><b>' })
    expect(text).not.toContain('<')
    expect(JSON.parse(text)['@graph'][1].description).toBe('a </script><b>')
  })
})

describe('robotsTxt and sitemapXml', () => {
  it('points robots.txt to the sitemap of the site', () => {
    expect(robotsTxt(settings)).toContain('Sitemap: https://example.com/sitemap.xml')
  })

  it('disallows nothing', () => {
    expect(robotsTxt(settings)).not.toContain('Disallow')
  })

  it('names the sitemap of the documentation when it shares the host', () => {
    const shared = { ...settings, docsSitemap: 'https://audio-router.de/docs/sitemap_index.xml' }
    expect(robotsTxt(shared)).toContain('Sitemap: https://audio-router.de/docs/sitemap_index.xml')
    expect(robotsTxt(settings).match(/^Sitemap:/gm)).toHaveLength(1)
  })

  it('lists each page once with the alternates', () => {
    const xml = sitemapXml(settings)
    expect(xml.split('<url>')).toHaveLength(7)
    for (const path of ['', '/imprint', '/privacy']) {
      expect(xml).toContain(`<loc>https://example.com/de-DE${path}</loc>`)
    }
    expect(xml).toContain('<loc>https://example.com/de-DE</loc>')
    expect(xml).toContain('hreflang="x-default" href="https://example.com/en-US"')
  })

  it('follows another address of the site', () => {
    const other = readSettings({ LANDING_SITE_URL: 'https://example.com' })
    expect(sitemapXml(other)).toContain('<loc>https://example.com/en-US</loc>')
  })
})

describe('the legal pages', () => {
  it('have their own canonical address and no structured data', () => {
    const head = buildHead({ ...input, path: '/imprint' })
    expect(head.link).toContainEqual({ rel: 'canonical', href: 'https://example.com/de-DE/imprint' })
    expect(head.link).toContainEqual({
      rel: 'alternate',
      hreflang: 'x-default',
      href: 'https://example.com/en-US/imprint',
    })
    expect(head.script).toEqual([])
  })
})
