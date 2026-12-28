// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import AppKit
import AudioRouterAppCore
import SwiftUI

/// The content of the menu bar menu: global toggle, one row per route, Settings, Quit.
struct ShellMenu: View {
    let model: ShellViewModel
    @Environment(\.openSettings) private var openSettings

    var body: some View {
        Toggle(
            MeterMenuTracker.routingTitle,
            isOn: Binding(
                get: { model.isOn },
                set: { on in Task { await model.setGlobalOn(on) } }))
        ErrorsEngineIssueRows(model: model)
        if !model.rows.isEmpty {
            Divider()
            ForEach(model.rows) { row in
                Toggle(
                    row.title,
                    isOn: Binding(
                        get: { row.isEnabled },
                        set: { model.setRouteEnabled(row.id, $0) }))
                ErrorsRouteIssueRows(model: model, routeID: row.id)
            }
            MeterMenuLines(model: model)
        }
        Divider()
        // An accessory app is not active, so the settings window would open behind other windows.
        // A gesture on a SettingsLink does not fire inside a menu, so a button activates the app first.
        Button(MeterMenuTracker.settingsTitle) {
            NSApp.activate()
            openSettings()
        }
        .keyboardShortcut(",")
        Button("Quit \(appDisplayName)") {
            NSApplication.shared.terminate(nil)
        }
        .keyboardShortcut("q")
    }
}
