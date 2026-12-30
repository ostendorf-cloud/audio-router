// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import messages from '../../i18n/locales/en-US.json'
import { ogHeight, ogPath, ogWidth } from '../../shared/og'
import { product } from '../../shared/product'
import { buildHead } from '../../shared/seo'
import { defaultLocale, type Settings } from '../../shared/settings'

const escapeAttribute = (value: string) => value.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;')

export default defineEventHandler((event) => {
  const settings = useRuntimeConfig(event).public as unknown as Settings
  const head = buildHead({
    settings,
    locale: defaultLocale,
    title: messages.meta.title.replace('{product}', product),
    description: messages.meta.description.replace('{product}', product),
    image: {
      url: `${settings.siteUrl}${ogPath(defaultLocale)}`,
      width: ogWidth,
      height: ogHeight,
      alt: messages.meta.imageAlt.replace('{product}', product),
    },
  })
  const meta = head.meta.map((tag) => {
    const attribute = 'property' in tag ? `property="${tag.property}"` : `name="${tag.name}"`
    return `<meta ${attribute} content="${escapeAttribute(tag.content)}">`
  }).join('\n')
  // Link preview crawlers read this entry page before the language selection script runs.
  return languageStartPage(event, product).replace('</head>', () => `${meta}\n</head>`)
})
