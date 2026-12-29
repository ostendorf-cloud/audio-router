// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

// The language that the first segment of a path names, or the default language, which has no prefix.
export function languageOf(path: string, languages: readonly string[], defaultLanguage: string): string {
  const first = path.split('/')[1] ?? ''
  return languages.includes(first) ? first : defaultLanguage
}

// The path without the prefix of the default language, or null when it has none. The result starts
// with exactly one slash, so `/en-US//example.com` never becomes an address of another host.
export function withoutDefaultPrefix(path: string, defaultLanguage: string): string | null {
  const prefix = `/${defaultLanguage}`
  if (path !== prefix && !path.startsWith(`${prefix}/`)) return null
  return `/${path.slice(prefix.length).replace(/^[/\\]+/, '')}`
}
