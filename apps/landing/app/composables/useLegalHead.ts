// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { product } from '../../shared/product'
import { ogHeight, ogPath, ogWidth } from '../../shared/og'
import { buildHead } from '../../shared/seo'

/** The head of the imprint and of the privacy page. The preview picture is the one of the start page. */
export function useLegalHead(path: string, title: () => string, description: () => string) {
  const { t, locale } = useI18n()
  const settings = useSiteSettings()
  useHead(() =>
    buildHead({
      settings,
      locale: locale.value,
      path,
      title: `${title()} | ${t('app.name', { product })}`,
      description: description(),
      image: {
        url: `${settings.siteUrl}${ogPath(locale.value)}`,
        width: ogWidth,
        height: ogHeight,
        alt: t('meta.imageAlt', { product }),
      },
    }),
  )
}
