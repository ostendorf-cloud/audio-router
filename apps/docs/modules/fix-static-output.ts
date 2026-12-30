// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { defineNuxtModule } from '@nuxt/kit'
import { fixSitemaps, removePreviews } from '../build/sitemap-alternates'
import { siteLocales } from '../site'

// The sitemap module lists a sitemap for every language of the theme and knows only some of the
// alternate links. After the prerender the sitemaps get the languages of the site and the
// alternate links of every page (build/sitemap-alternates.ts), and the previews of the layer, a
// development aid, are left out of the files.
export default defineNuxtModule({
  meta: { name: 'fix-static-output' },
  setup(_options, nuxt) {
    nuxt.hook('nitro:init', (nitro) => {
      const { publicDir } = nitro.options.output
      const base = nuxt.options.app.baseURL.replace(/\/+$/, '')
      nitro.hooks.hook('prerender:done', async ({ prerenderedRoutes }) => {
        if (base) {
          const files = new Set(prerenderedRoutes.map(({ fileName }) => fileName))
          for (const file of files) {
            if (!file?.endsWith('/index.html')) continue
            const path = join(publicDir, file)
            const html = await readFile(path, 'utf8')
            if (!html.includes('<meta http-equiv="refresh"')) continue
            // Duxt 0.29 writes section redirects without the base path in both targets.
            const corrected = html.replace(
              /(<meta http-equiv="refresh" content="0; url=|<script>location\.replace\(")(\/(?!\/)[^"]*)/g,
              (match: string, prefix: string, target: string) =>
                target === base || target.startsWith(`${base}/`) ? match : `${prefix}${base}${target}`,
            )
            if (corrected !== html) await writeFile(path, corrected)
          }
        }
        await fixSitemaps(publicDir, [...siteLocales], siteLocales[0])
      })
      // The static files of the layer are copied when the build ends, after the prerender.
      nitro.hooks.hook('compiled', async () => {
        await removePreviews(nitro.options.output.publicDir)
      })
    })
  },
})
