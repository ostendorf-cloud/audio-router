// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { START_LOCATION } from 'vue-router'
import { languageOf, withoutDefaultPrefix } from '../utils/language-path'

// Two corrections of the duxt layer, which the static files do not need.
//
// The layer sometimes keeps the sidebar, the breadcrumb and the links to the next page in the old
// language when the language changes without a page load. A change of the language therefore loads
// the page. The default language has no prefix, so an address with it leads to the one without.
export default defineNuxtPlugin({
  name: 'language-switch',
  setup(nuxtApp) {
    const router = useRouter()
    const { defaultLocale, localeCodes } = nuxtApp.$i18n
    const base = useRuntimeConfig().app.baseURL.replace(/\/+$/, '')
    const { origin, pathname, search, hash } = window.location

    const target = withoutDefaultPrefix(pathname.slice(base.length), defaultLocale)
    if (target !== null) window.location.replace(`${origin}${base}${target}${search}${hash}`)

    router.beforeEach((to, from) => {
      if (from === START_LOCATION) return
      const codes = localeCodes.value
      if (languageOf(to.path, codes, defaultLocale) === languageOf(from.path, codes, defaultLocale)) return
      window.location.assign(router.resolve(to.fullPath).href)
      return false
    })
  },
})
