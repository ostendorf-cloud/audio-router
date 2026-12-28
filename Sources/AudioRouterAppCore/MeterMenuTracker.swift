// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import Foundation

/// Drives the `menu` client of the `MeterPoller` from the tracking of the menu bar menu.
///
/// A `MenuBarExtra` in menu style turns its content into `NSMenuItem`s. `onAppear` and
/// `onDisappear` of that content are not tied to opening and closing the menu, so the app does not
/// use them. It listens to `NSMenu.didBeginTrackingNotification` and
/// `NSMenu.didEndTrackingNotification` instead and calls this type.
///
/// Which menu is ours: the app cannot reach the `NSMenu` of the status item, so it passes the item
/// titles of the menu that is tracked, and the tracker accepts it only when `ownsMenu` says so. That
/// requires both the routing toggle and the settings button for begin and end alike.
///
/// A begin twice and an end once leave the menu closed, because the poller keeps its clients as a set.
@MainActor
public final class MeterMenuTracker {
    public nonisolated static let routingTitle = "Routing"
    public nonisolated static let settingsTitle = "Settings\u{2026}"

    /// True for the item titles of the menu bar menu of this app.
    public nonisolated static func ownsMenu(itemTitles: [String]) -> Bool {
        itemTitles.contains(routingTitle) && itemTitles.contains(settingsTitle)
    }

    private let poller: MeterPoller

    public init(poller: MeterPoller) {
        self.poller = poller
    }

    /// A menu started tracking. Missing titles cannot identify the menu.
    public func menuDidBeginTracking(itemTitles: [String]? = nil) {
        guard let itemTitles, Self.ownsMenu(itemTitles: itemTitles) else { return }
        poller.start(.menu)
    }

    /// A menu ended tracking.
    public func menuDidEndTracking(itemTitles: [String]? = nil) {
        guard let itemTitles, Self.ownsMenu(itemTitles: itemTitles) else { return }
        poller.stop(.menu)
    }
}
