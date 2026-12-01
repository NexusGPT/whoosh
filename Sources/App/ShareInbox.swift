import Foundation

/// The app's side of "Share to Whoosh" (screen 71; written by the root from the share part's patch, round 5). The share extension copies each
/// shared file into <PhoneSharedFolder.folder("share-inbox")>/<id>/<slot>/ (slot "00", "01" ...: the file's place in the share) and opens whoosh://share/<id>; the link is registered by
/// PhoneOutsideRegistration and lands in `open`. The extension's side is apps/ios/ShareExtension (the share part's). Nothing is sent.
@MainActor
enum ShareInbox {
    static let folder = "share-inbox"
    static let host = "share"
    static let maxFiles = 10            // docs/CONSTANTS.md SHARE_MAX_FILES
    static let keepHours = 24           // docs/CONSTANTS.md SHARE_KEEP_H: a hand-off folder older than this is removed
    private static let maxFolders = 100 // a sweep never lists more than this
    private static var taken: Set<String> = []

    /// `whoosh://share/<id>`: the id, or nil for any other link. An id is a UUID (36 hex digits and dashes), so a path can never leave the root.
    static func handoffId(_ url: URL) -> String? {
        guard url.scheme == PhoneSharedFolder.scheme, url.host == host else { return nil }
        let id = url.pathComponents.filter { $0 != "/" }.first ?? ""
        return id.count == 36 && id.allSatisfy({ $0.isHexDigit || $0 == "-" }) ? id : nil
    }

    /// The link's handler: New message opens with each shared file as a tile. A link whose folder is missing or already taken opens nothing.
    /// A New message already open keeps its draft and takes the files too.
    static func open(_ url: URL) -> Bool {
        guard let id = handoffId(url) else { return false }
        let files = take(id)
        guard !files.isEmpty else { return false }
        if !ComposerModel.shared.isOpen { PhoneRouter.shared.compose() }
        for u in files { _ = ComposerModel.shared.attach(u) }
        return true
    }

    /// The files of one share, once, in the order they were shared: the slot folders sorted ("00", "01" ...), the one file in each. A second link
    /// with the same id (a double tap, a retry) gives none. Unknown id: none. A directory listing has no order of its own, so the order is the slots'.
    /// Each name is made ONE Unicode form, NFC (precomposed: the form a mail's file name travels in), here where the app takes the file over:
    /// the tile and the name the attachment carries when the mail is sent both come from this URL. The system may hand the name decomposed (NFD).
    static func take(_ id: String) -> [URL] {
        guard let root = PhoneSharedFolder.folder(folder), !taken.contains(id) else { return [] }
        let dir = root.appendingPathComponent(id, isDirectory: true)
        let fm = FileManager.default
        guard let slots = try? fm.contentsOfDirectory(atPath: dir.path), !slots.isEmpty else { return [] }
        taken.insert(id)
        sweep(root, except: id)
        return slots.sorted().prefix(maxFiles).compactMap { slot in
            let sub = dir.appendingPathComponent(slot, isDirectory: true)
            guard let name = (try? fm.contentsOfDirectory(atPath: sub.path))?.first else { return nil }
            return sub.appendingPathComponent(name.precomposedStringWithCanonicalMapping)
        }
    }

    private static func sweep(_ root: URL, except id: String) {
        let fm = FileManager.default
        let old = Date().addingTimeInterval(-Double(keepHours) * 3600)
        guard let dirs = try? fm.contentsOfDirectory(at: root, includingPropertiesForKeys: [.contentModificationDateKey]) else { return }
        for d in dirs.prefix(maxFolders) where d.lastPathComponent != id {
            if let m = try? d.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate, m < old { try? fm.removeItem(at: d) }
        }
    }
}
