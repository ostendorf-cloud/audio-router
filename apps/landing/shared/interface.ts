// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import { version } from '../package.json'
import { product } from './product'

// The interface of the app as the landing page draws it: the open menu and the settings window, in the
// healthy state with three running routes. The page has no image of them, because an agent has no display
// and no audio. The drawing is HTML and CSS (MenuIllustration.vue, SettingsIllustration.vue), and every
// text of the app in it comes from here. The app is English only, so none of it is an i18n key.
// tests/content.test.ts checks each fixed text against the Swift files, so the drawing follows the app.
//
// Sources, from the repository root:
//   menu            Sources/AudioRouterApp/ShellMenu.swift, MeterViews.swift (MeterMenuLines),
//                   Sources/AudioRouterAppCore/ShellState.swift (ShellRouteRow.title, ShellRowState.text),
//                   MeterMenuTracker.swift (routingTitle, settingsTitle)
//   settings        Sources/AudioRouterApp/ShellSettings.swift, EditorRouteList.swift, MeterViews.swift
//                   (MeterRow, MeterBar), LoginItemSection.swift,
//                   Sources/AudioRouterAppCore/EditorViewModel.swift (rows), EditorTypes.swift (pairLabel)
//   meter fraction  Sources/AudioRouterAppCore/MeterLevel.swift (fraction)

/** The texts of the app that the drawing spells. The test finds each of them in the Swift files. */
export const appText = {
  routing: 'Routing',
  running: 'Running',
  settings: 'Settings…',
  settingsShortcut: '⌘,',
  quit: `Quit ${product}`,
  quitShortcut: '⌘Q',
  routes: 'Routes',
  levels: 'Levels',
  startup: 'Startup',
  startAtLogin: 'Start at login',
  about: 'About',
  appName: product,
  edit: 'Edit',
  delete: 'Delete',
  addRoute: 'Add route…',
  unit: ' dBFS',
  detailTo: ' to ',
  detailChannels: ', channels ',
} as const

/** The title of the settings window: the CFBundleName of Resources/Info.plist.template and "Settings". */
export const settingsWindowTitle = `${product} Settings`

export const aboutVersion = version
export const deviceName = 'Audio Interface'

/** The lowest value of a meter, see `MeterLevel.floorDBFS`. */
export const floorDBFS = -60

export interface DemoRoute {
  name: string
  bundleID: string
  /** The first channel of the destination pair. */
  firstChannel: number
  peakDBFS: number
  rmsDBFS: number
}

export const demoRoutes: readonly DemoRoute[] = [
  { name: 'Spotify', bundleID: 'com.spotify.client', firstChannel: 3, peakDBFS: -12.4, rmsDBFS: -19.8 },
  { name: 'Chrome', bundleID: 'com.google.Chrome', firstChannel: 5, peakDBFS: -18.1, rmsDBFS: -24.6 },
  { name: 'Discord', bundleID: 'com.hnc.Discord', firstChannel: 7, peakDBFS: -15.7, rmsDBFS: -22.3 },
]

/** The bar length from 0 (-60 dBFS) to 1 (0 dBFS), as `MeterLevel.fraction`. */
export function fraction(dBFS: number): number {
  return Math.min(Math.max((dBFS - floorDBFS) / -floorDBFS, 0), 1)
}

/** The peak with one decimal, as `MeterLevel.peakText`. */
export function peakText(route: DemoRoute): string {
  return route.peakDBFS.toFixed(1)
}

/** `Spotify: Running`, as `ShellRouteRow.title`. */
export function menuTitle(route: DemoRoute): string {
  return `${route.name}: ${appText.running}`
}

/** `Spotify  -12.4 dBFS` with two spaces, as `MeterMenuLines`. */
export function menuLevelLine(route: DemoRoute): string {
  return `${route.name}  ${peakText(route)}${appText.unit}`
}

/** `3,4`, as `EditorText.pairLabel`. */
export function pairLabel(route: DemoRoute): string {
  return `${route.firstChannel},${route.firstChannel + 1}`
}

/** `com.spotify.client to Audio Interface, channels 3,4`, as `EditorViewModel.rows`. */
export function routeDetail(route: DemoRoute): string {
  return `${route.bundleID}${appText.detailTo}${deviceName}${appText.detailChannels}${pairLabel(route)}`
}

/** The width of a bar in percent. */
export function barPercent(dBFS: number): string {
  return `${(fraction(dBFS) * 100).toFixed(1)}%`
}
