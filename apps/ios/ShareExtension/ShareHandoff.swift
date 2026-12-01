import Foundation

/// How a shared file gets from the share extension to the app (screen 71). The file never leaves this phone: the extension copies it into the
/// share part's folder of the shared root (Sources/App/PhoneSharedFolder.swift, compiled into this target by apps/ios/project.yml), and the app takes it from there.
///   folder  : PhoneSharedFolder.folder("share-inbox")/<uuid>/<slot>/<the file, its own name>   (the name is made ONE Unicode form, NFC precomposed, the form a mail's file name travels in; no letter is added, dropped or folded)
///   slot    : two digits, "00", "01" ... the place the file had in the share. A directory listing has no order of its own, so the order travels
///             in the slot folder names; the app reads the slots sorted and takes the one file in each (Sources/App/ShareInbox.swift).
///   link    : <PhoneSharedFolder.scheme>://share/<uuid>                                 (registered by the root; ShareInbox.open opens New message with a tile per file)
/// No group id, scheme or path is typed here. The app's side is Sources/App/ShareInbox.swift; the check reads both (checks/sharephone-check.py, IP-share-5).
enum ShareHandoff {
    static let folder = "share-inbox"
    static let host = "share"
    /// The most files one share carries. Every loop over what the system hands over stops here (docs/CONSTANTS.md row SHARE_MAX_FILES).
    static let maxFiles = 10

    /// A new folder for one share: its id and its URL, or nil when the root cannot be made.
    static func begin() -> (id: String, dir: URL)? {
        guard let root = PhoneSharedFolder.folder(folder) else { return nil }
        let id = UUID().uuidString
        let dir = root.appendingPathComponent(id, isDirectory: true)
        do { try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true) } catch { return nil }
        return (id, dir)
    }

    /// The slot folder's name for the file at this place of the share ("00" ... "09": the cap is 10, so two digits sort as numbers).
    static func slotName(_ index: Int) -> String { String(format: "%02d", index) }

    /// Copies one file into its slot of the share's folder under its own name in NFC. The slot comes from the file's place in the share, never from the
    /// order the copies finish in (the system's callbacks finish in any order). One file per slot, so two files of one name never meet.
    @discardableResult
    static func put(_ source: URL, into dir: URL, slot: Int) -> Bool {
        let fm = FileManager.default
        let folder = dir.appendingPathComponent(slotName(slot), isDirectory: true)
        // the system may hand the name decomposed (NFD, a letter then a combining mark): the file lands on disk under the one form, NFC, so every reader of the
        // name (the app's tile, the core, the sent mail) starts from the same letters
        let target = folder.appendingPathComponent(source.lastPathComponent.precomposedStringWithCanonicalMapping)
        do {
            try fm.createDirectory(at: folder, withIntermediateDirectories: true)
            try fm.copyItem(at: source, to: target)
        } catch { return false }
        return true
    }

    static func link(_ id: String) -> URL? { URL(string: "\(PhoneSharedFolder.scheme)://\(host)/\(id)") }
}
