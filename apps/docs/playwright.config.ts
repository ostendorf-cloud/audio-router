// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { defineConfig, devices } from '@playwright/test'

// The suite runs against a file server that serves the build with the placeholders of the image, as
// the container does (`scripts/site_server.py`). `task check:docs-e2e` builds the site first. Two
// servers run: one at the root and one below the base path /docs.
// DOCS_E2E_PORT moves both ports, when another run on the same machine holds them.
const port = Number(process.env.DOCS_E2E_PORT ?? 4291)

const server = (listen: number, base: string) => ({
  command: 'python ../../scripts/site_server.py',
  url: `http://127.0.0.1:${listen}${base}/getting-started/what-is-audio-router`,
  reuseExistingServer: false,
  env: {
    STATIC_SERVER_DIR: '.output/public',
    STATIC_SERVER_MANIFEST: '../../build/docs/static-server.yaml',
    STATIC_SERVER_LISTEN_ADDR: `127.0.0.1:${listen}`,
    STATIC_SERVER_PUBLIC_URL: `http://127.0.0.1:${listen}${base}`,
  },
})

const chrome = devices['Desktop Chrome']

export default defineConfig({
  testDir: 'e2e',
  testMatch: '**/*.spec.ts',
  fullyParallel: true,
  retries: 0,
  reporter: [['list']],
  use: { actionTimeout: 5_000, trace: 'off' },
  projects: [
    { name: 'root', use: { ...chrome, baseURL: `http://127.0.0.1:${port}/` } },
    { name: 'base-path', use: { ...chrome, baseURL: `http://127.0.0.1:${port + 1}/docs/` } },
  ],
  webServer: [server(port, ''), server(port + 1, '/docs')],
})
