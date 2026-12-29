// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, symlinkSync } from 'node:fs'
import { dirname, join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test } from 'node:test'

const app = join(dirname(fileURLToPath(import.meta.url)), '..')

// Keep Nuxt output, caches and the content database separate from the image build.
// At the same depth as apps/docs, the copy still resolves ../../docs.
const copy = join(app, '../../.task/robots-test')
const notCopied = new Set([
  'node_modules',
  '.nuxt',
  '.output',
  '.data',
  'dist',
  'test-results',
  'playwright-report',
])

function copyApp(): void {
  rmSync(copy, { recursive: true, force: true })
  cpSync(app, copy, { recursive: true, filter: (from) => !notCopied.has(relative(app, from)) })
  mkdirSync(join(copy, 'node_modules'))
  // Link entries individually so the copy has its own .cache.
  for (const name of readdirSync(join(app, 'node_modules'))) {
    if (name !== '.cache') {
      symlinkSync(join(app, 'node_modules', name), join(copy, 'node_modules', name))
    }
  }
}

// A module that logs an error ends up here as `[name]  ERROR  ...`, the build itself as ` ERROR  ...`.
const errorLine = /^(\[[^\]]+\])?\s*ERROR\b/

test('the build under a base path logs no error and writes the robots.txt of the app', () => {
  copyApp()
  // Run Nuxt directly because the copy is outside the pnpm workspace packages.
  const run = spawnSync(join(copy, 'node_modules/.bin/nuxt'), ['generate'], {
    cwd: copy,
    encoding: 'utf8',
    env: {
      ...process.env,
      NO_COLOR: '1',
      NUXT_APP_BASE_URL: '/docs',
      DOCS_SITE_URL: 'https://example.com/docs',
    },
  })
  const output = `${run.stdout}${run.stderr}`
  assert.equal(run.status, 0, output)
  const errors = output.split('\n').filter((line) => errorLine.test(line.trim()))
  assert.deepEqual(errors, [], 'the build logged errors')

  const lines = readFileSync(join(copy, '.output/public/robots.txt'), 'utf8').split('\n')
  assert.ok(lines.includes('User-agent: *'))
  assert.ok(lines.includes('Allow: /'))
  assert.deepEqual(
    lines.filter((line) => line.startsWith('Sitemap:')),
    ['Sitemap: https://example.com/docs/sitemap_index.xml'],
  )
  // Keep the copy on failure for inspection.
  rmSync(copy, { recursive: true })
})
