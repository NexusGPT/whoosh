import Foundation

// The app's links (round 5; docs/IPHONE-CONTRACT.md section 10): `whoosh://<host>...` is registered like a screen, from a registration file,
// and `PhoneRouter.open(url:)` asks this registry. No part edits PhoneRouter.swift to add a link. Host grammar: ^[a-z][a-z0-9-]*$, unique.

@MainActor
extension PhoneRegistry {
    private static var linkHandlers: [String: @MainActor (URL) -> Bool] = [:]

    /// What a registration calls, written with `host:` on the same line as `addLink(` (checks/iphone/run.py --routes R7 reads it).
    static func addLink(host: String, handler: @escaping @MainActor (URL) -> Bool) {
        guard linkHandlers[host] == nil else { conflicts.append("link " + host); return }
        linkHandlers[host] = handler
    }

    /// The handler of a link of the app's scheme, or nil (another scheme, a host no part registered).
    static func link(_ url: URL) -> (@MainActor (URL) -> Bool)? {
        registerAll()
        guard url.scheme == PhoneSharedFolder.scheme, let host = url.host else { return nil }
        return linkHandlers[host]
    }

    static var linkHosts: [String] { registerAll(); return linkHandlers.keys.sorted() }
}

/// What the app received (root part, round 9): on a TEST copy only (WHOOSH_SOCKET_DIR set), each link `PhoneRouter.open(url:)` was handed, whether a
/// part registered its host and what the handler answered, one line in <PhoneSharedFolder.folder("links")>/received.log. The link cases of
/// checks/iphone/lib/links.py read it from the host, so a red names its side: never received (the system or the view never handed it over), not
/// registered, or answered false. A build without the test socket writes nothing.
enum PhoneLinkLog {
    static let folder = "links"
    static let file = "received.log"

    #if os(macOS) || DEBUG   // root round 15e: no test name in a Release iPhone build (the log is a test copy's)
    static func record(_ url: URL, registered: Bool, answered: Bool) {
        guard !(ProcessInfo.processInfo.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty, let dir = PhoneSharedFolder.folder(folder) else { return }
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let path = dir.appendingPathComponent(file)
        let line = Data("\(url.absoluteString) registered=\(registered) answered=\(answered)\n".utf8)
        if let h = try? FileHandle(forWritingTo: path) {
            defer { try? h.close() }
            _ = try? h.seekToEnd()
            try? h.write(contentsOf: line)
        } else {
            try? line.write(to: path)
        }
    }
    #else
    static func record(_ url: URL, registered: Bool, answered: Bool) {}
    #endif
}
