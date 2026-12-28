// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { product } from '../shared/product.ts'

// `pnpm --filter @audio-router/landing exec node scripts/og-image.ts`: makes the picture for link
// previews, one for each language.
//
// A link preview wants a picture of 1200 by 630 pixels from the own origin. The picture shows the mark,
// the name and the headline of the page, drawn as SVG and saved as PNG. It shows no picture of the interface. The
// headline comes from the message files, so the picture says what the page says. The files are
// committed: a build needs no font. Run it again after the headline changed.
import { mkdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'
import { locales } from '../shared/settings.ts'
import { ogHeight, ogName, ogWidth } from '../shared/og.ts'

const outDir = fileURLToPath(new URL('../public/og', import.meta.url))
const localeDir = fileURLToPath(new URL('../i18n/locales', import.meta.url))

// The colors of the light theme of the page and the two ends of the gradient of the app icon. This
// script is the only place besides the token file.
const background = '#ffffff'
const foreground = '#1d2024'
const blue = '#1b4db3'
const teal = '#0a7f7c'
const muted = '#5c6670'

const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Breaks a text into lines of at most `width` characters, at spaces. */
export function wrap(text: string, width: number): string[] {
  const out: string[] = []
  let line = ''
  for (const word of text.split(' ')) {
    if (line !== '' && `${line} ${word}`.length > width) {
      out.push(line)
      line = word
    } else {
      line = line === '' ? word : `${line} ${word}`
    }
  }
  if (line !== '') out.push(line)
  return out
}

function svg(title: string): string {
  const titleLines = wrap(title, 26)
    .map(
      (text, i) =>
        `<text x="72" y="${330 + i * 84}" font-size="72" font-weight="700" fill="${foreground}">${escape(text)}</text>`,
    )
    .join('')
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${ogWidth}" height="${ogHeight}" viewBox="0 0 ${ogWidth} ${ogHeight}" font-family="-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif">
<defs>
<radialGradient id="glow-blue" cx="0.1" cy="0" r="0.7"><stop offset="0" stop-color="${blue}" stop-opacity="0.22"/><stop offset="1" stop-color="${blue}" stop-opacity="0"/></radialGradient>
<radialGradient id="glow-teal" cx="0.95" cy="0.2" r="0.6"><stop offset="0" stop-color="${teal}" stop-opacity="0.2"/><stop offset="1" stop-color="${teal}" stop-opacity="0"/></radialGradient>
<linearGradient id="body" x1="100" y1="100" x2="924" y2="924" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="${blue}"/><stop offset="1" stop-color="${teal}"/></linearGradient>
</defs>
<rect width="${ogWidth}" height="${ogHeight}" fill="${background}"/>
<rect width="${ogWidth}" height="${ogHeight}" fill="url(#glow-blue)"/>
<rect width="${ogWidth}" height="${ogHeight}" fill="url(#glow-teal)"/>
<g transform="translate(60 44) scale(0.1)"><path fill="url(#body)" d="M360 100 H664 C864 100 924 160 924 360 V664 C924 864 864 924 664 924 H360 C160 924 100 864 100 664 V360 C100 160 160 100 360 100 Z"/><g transform="translate(512 512) scale(40) translate(-8 -7.5)" fill="none" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M1 7.5 C1.75 7.5 2 5.5 2.75 5.5 C3.5 5.5 3.75 9.5 4.5 9.5 C5.25 9.5 5.5 7.5 6.25 7.5 H7.5"/><path d="M7.5 7.5 C9.5 7.5 9.75 4.25 11.75 4.25 H15"/><path d="M7.5 7.5 C9.5 7.5 9.75 10.75 11.75 10.75 H15"/></g></g>
<text x="170" y="112" font-size="40" font-weight="700" fill="${blue}">${escape(product)}</text>
${titleLines}
<text x="72" y="560" font-size="30" fill="${muted}">Apache-2.0</text>
</svg>`
}

await mkdir(outDir, { recursive: true })
for (const locale of locales) {
  const messages = JSON.parse(await readFile(join(localeDir, `${locale}.json`), 'utf8')) as {
    hero: { title: string }
  }
  const target = join(outDir, ogName(locale))
  await sharp(Buffer.from(svg(messages.hero.title))).png({ compressionLevel: 9 }).toFile(target)
  console.log(`og-image: ${locale} -> ${target}`)
}
