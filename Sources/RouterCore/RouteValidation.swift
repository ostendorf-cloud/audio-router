// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import Foundation

/// Why a route does not fit the devices and processes of the moment.
public enum RouteValidationError: Error, Equatable, Sendable, CustomStringConvertible {
    case emptyBundleID(route: UUID)
    case unknownDevice(route: UUID, uid: String)
    /// The destination pair needs channels `first` and `first + 1`, the device has fewer.
    case pairOutOfRange(route: UUID, first: Int, deviceChannels: Int)
    /// Two routes carry the same id. Reported for every later route with that id.
    case duplicateRouteID(route: UUID)

    /// The route the error is about.
    public var routeID: UUID {
        switch self {
        case .emptyBundleID(let route), .unknownDevice(let route, _), .pairOutOfRange(let route, _, _),
            .duplicateRouteID(let route):
            return route
        }
    }

    public var description: String {
        switch self {
        case .emptyBundleID(let route):
            return "route \(Self.label(route)): the bundle id is empty"
        case .unknownDevice(let route, let uid):
            return "route \(Self.label(route)): no output device with uid \(uid)"
        case .pairOutOfRange(let route, let first, let deviceChannels):
            return
                "route \(Self.label(route)): channels \(first),\(first + 1) do not fit a device with "
                + "\(deviceChannels) output channels"
        case .duplicateRouteID(let route):
            return "route \(Self.label(route)): the route id is used more than once"
        }
    }

    private static func label(_ id: UUID) -> String {
        id.uuidString.lowercased()
    }
}

/// Checks routes against a snapshot of the devices and processes.
public enum RouteValidator {
    /// Returns every problem, in route order. An empty result means the routes are valid.
    ///
    /// An app that is not running is not an error: the route waits for it. So `processes` does not
    /// decide anything yet. It is part of the signature so the check can grow without a new API.
    ///
    /// A disabled route to an unplugged device is a normal state. So a disabled route is checked
    /// for an empty bundle id and a duplicate route id only. It skips the device and pair checks.
    ///
    /// Several enabled routes may write the same channel pair of the same device, or pairs that
    /// overlap by one channel, for example 3,4 and 4,5. That is not an error. Whether such routes
    /// mix cleanly on a real device is not measured.
    public static func validate(
        _ routes: [Route], devices: [OutputDevice], processes: [AudioProcess]
    ) -> [RouteValidationError] {
        _ = processes
        var errors: [RouteValidationError] = []
        var seenIDs: Set<UUID> = []
        for route in routes {
            if !seenIDs.insert(route.id).inserted {
                errors.append(.duplicateRouteID(route: route.id))
            }
            if route.appBundleID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                errors.append(.emptyBundleID(route: route.id))
            }
            guard route.enabled else { continue }
            guard let device = devices.first(where: { $0.uid == route.destinationUID }) else {
                errors.append(.unknownDevice(route: route.id, uid: route.destinationUID))
                continue
            }
            if route.destinationPair.second > device.channelCount {
                errors.append(
                    .pairOutOfRange(
                        route: route.id, first: route.destinationPair.first, deviceChannels: device.channelCount))
                continue
            }
        }
        return errors
    }
}
