// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

// The screenshot of the page: the open menu with one running route, in a light and a dark file. The
// owner captures both on macOS 27, because an agent has no display and no audio, and a mock-up is not
// allowed. A test keeps the files and these sizes equal, so the markup reserves the right space.
// The size is in pixels of the file. Capture at this size, or change it here and in the files together.

export const screenshotWidth = 720
export const screenshotHeight = 900
export const screenshotDirectory = 'screenshots'
export const screenshotModes = ['light', 'dark'] as const
export type ScreenshotMode = (typeof screenshotModes)[number]

export function screenshotName(mode: ScreenshotMode): string {
  return `menu-${mode}.png`
}

/** The path of a screenshot below the site, without the base path. */
export function screenshotPath(mode: ScreenshotMode): string {
  return `/${screenshotDirectory}/${screenshotName(mode)}`
}
