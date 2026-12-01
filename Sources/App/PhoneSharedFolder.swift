import Foundation

/// The one place the iPhone app and its three extensions share (docs/IPHONE-CONTRACT.md section 10). This file is compiled into the app
/// (WhooshUI) AND into each extension target (apps/ios/project.yml lists it in their sources), so both sides read one function and one id.
/// Foundation only: an extension links nothing else of the app. Nothing leaves the phone: the group is a folder on this device.
enum PhoneSharedFolder {
    /// The app group of the app, the Home widgets, the Live Activity and the share extension (their entitlements in apps/ios/App/Config).
    static let appGroup = "group.io.nexus.whoosh"
    /// The app's link scheme (CFBundleURLTypes in apps/ios/project.yml; the Mac's MacShellLinks.scheme). Hosts register in PhoneRegistry.
    static let scheme = "whoosh"

    /// The shared root: on a test copy (WHOOSH_SOCKET_DIR set) the test folder itself, so a check reads it from the host; else the app
    /// group's container. Nil when neither exists (an unsigned build outside the rig: the group is not granted).
    static func root(environment: [String: String] = ProcessInfo.processInfo.environment) -> URL? {
        #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build
        if let dir = environment["WHOOSH_SOCKET_DIR"], !dir.isEmpty { return URL(fileURLWithPath: dir, isDirectory: true) }
        #endif
        return FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroup)
    }

    /// One part's folder under the shared root (`share-inbox`, `widgets`): named by its part, never shared by two.
    static func folder(_ name: String, environment: [String: String] = ProcessInfo.processInfo.environment) -> URL? {
        root(environment: environment)?.appendingPathComponent(name, isDirectory: true)
    }
}
