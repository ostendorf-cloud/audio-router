// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { defineConfig, devices } from '@playwright/test'

// The suite runs against a file server that serves the build with the placeholders of the image,
// as the container does: `scripts/site_server.py` reads the settings of the base image
// (STATIC_SERVER_*) and writes the values into the files when it starts. `task check:landing-e2e`
// builds the site first. Two servers run: one with both legal addresses set and one with none, so
// a test can see the links of the footer appear and disappear.
// LANDING_E2E_PORT moves both ports, when another run on the same machine holds them.
const port = Number(process.env.LANDING_E2E_PORT ?? 4281)
const bare = port + 1

const server = (listen: number, legal: Record<string, string>) => ({
  command: 'python ../../scripts/site_server.py',
  url: `http://127.0.0.1:${listen}/en-US`,
  reuseExistingServer: false,
  env: {
    STATIC_SERVER_DIR: '.output/public',
    STATIC_SERVER_MANIFEST: '../../build/landing/static-server.yaml',
    STATIC_SERVER_LISTEN_ADDR: `127.0.0.1:${listen}`,
    STATIC_SERVER_PUBLIC_URL: `http://127.0.0.1:${listen}`,
    STATIC_SERVER_VAR_REPOSITORY_URL: 'https://github.com/example/audio-router',
    ...legal,
  },
})

export default defineConfig({
  testDir: 'e2e',
  testMatch: '**/*.spec.ts',
  fullyParallel: true,
  retries: 0,
  reporter: [['list']],
  use: { baseURL: `http://127.0.0.1:${port}`, trace: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    server(port, {
      STATIC_SERVER_VAR_IMPRINT_URL: 'https://example.com/imprint',
      STATIC_SERVER_VAR_PRIVACY_URL: 'https://example.com/privacy',
    }),
    server(bare, { STATIC_SERVER_VAR_IMPRINT_URL: '', STATIC_SERVER_VAR_PRIVACY_URL: '' }),
  ],
})
