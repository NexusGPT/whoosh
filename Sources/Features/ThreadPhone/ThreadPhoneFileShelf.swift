import Foundation
#if os(iOS)
import QuickLook
#endif

/// One file of the open mail as the core lists it, read off the main thread (unit A1): its place in the list, its name, the core's path when
/// the file is on this iPhone and whether that path is on the disk now (the Mac's rule, AttachmentCoreSource.url(of:): a path that is gone
/// counts as not here). `id` is nil for a name the thread lists before the core's list has landed.
struct ThreadFileItem: Sendable, Equatable {
    let index: Int
    let id: String?
    let name: String
    let path: String?
    let onDisk: Bool
    /// The Files list's place word, as before unit A1: the core gave a path.
    var local: Bool { path != nil }
    /// The file's kind as the name says it (lower case, "" without an extension).
    var kind: String { (name as NSString).pathExtension.lowercased() }
}

/// What the preview page draws under its head (unit A1, the lead's design): the system's viewer, the wait, or the failure.
enum ThreadFileShown: Equatable {
    case viewer(String)
    case downloading
    case failed(String)

    /// The word the socket serves (`state`).
    var word: String {
        switch self { case .viewer: "viewer"; case .downloading: "downloading"; case .failed: "failed" }
    }
}

/// The open mail's files, held in the part's state (ruling A1.2: no store read in a view's body). Read once when the mail opens and again
/// when the thread stream says a file of this mail changed; each read runs off the main thread and lands on it. A tap on a file that is not
/// on this iPhone asks the engine for it (`Command.downloadAttachment`, as the Mac does) and the page follows the stream's word.
@MainActor @Observable
final class ThreadFileShelf {
    static let shared = ThreadFileShelf()

    enum Load: Equatable { case downloading, failed(String) }

    /// The mail whose files are held.
    private(set) var messageId: String?
    /// The core's list for that mail; nil until the first read lands.
    private(set) var items: [ThreadFileItem]?
    /// The asks in flight or refused, by the file's id.
    private(set) var loads: [String: Load] = [:]
    /// The page's file waiting for the first read (a tap before the list landed).
    @ObservationIgnored private var wanted: Int?
    /// Files the stream said landed: a re-read that finds no file on the disk for one of them says so (never a wait without end).
    @ObservationIgnored private var landed: Set<String> = []
    @ObservationIgnored private var generation = 0
    @ObservationIgnored private var subscription: UInt64?
    @ObservationIgnored private let sink = ThreadFileSink()

    private init() {}

    /// The mail opened (or changed): its files are read once, off the main thread.
    func follow(_ id: String, _ m: AppModel) {
        guard id != messageId else { return }
        forget()
        messageId = id
        listen(m)
        read(id, m)
    }

    /// The mail closed: nothing is held.
    func forget() {
        generation += 1
        messageId = nil; items = nil; loads = [:]; wanted = nil; landed = []
    }

    private func listen(_ m: AppModel) {
        guard subscription == nil else { return }
        subscription = m.core.subscribe(stream: .thread, sink: sink)
    }

    private func read(_ id: String, _ m: AppModel) {
        let core = m.core, gen = generation
        Task.detached(priority: .userInitiated) {
            let rows = core.attachments(messageId: id).filter { !$0.inline }.enumerated().map { i, f in
                ThreadFileItem(index: i, id: f.id, name: f.fileName, path: f.localPath,
                               onDisk: f.localPath.map { $0.hasPrefix("/") && FileManager.default.fileExists(atPath: $0) } ?? false)
            }
            await MainActor.run { ThreadFileShelf.shared.land(rows, id, gen) }
        }
    }

    private func land(_ rows: [ThreadFileItem], _ id: String, _ gen: Int) {
        guard gen == generation, id == messageId else { return }   // read for a mail that has closed since
        items = rows
        for f in rows {
            guard let fid = f.id else { continue }
            if f.onDisk { loads[fid] = nil; landed.remove(fid) }
            else if landed.contains(fid) { landed.remove(fid); loads[fid] = .failed("") }   // the stream said it landed, the disk has no file
        }
        if let i = wanted { wanted = nil; ask(i, AppModel.shared) }
    }

    /// The page of file `index` is up: a file not on this iPhone is asked for once. A second call asks nothing while it downloads AND after
    /// a refusal: the tap asks first and the page's own ask when it appears comes after it (the device run of d37094624: that second ask
    /// turned the refusal back into a wait with no Try again). Only Try again (retry, which clears the refusal first) asks again.
    func ask(_ index: Int, _ m: AppModel) {
        guard let items else { wanted = index; return }
        guard let f = items.first(where: { $0.index == index }), let fid = f.id else { return }
        if f.onDisk { let core = m.core; Task.detached(priority: .utility) { _ = try? core.run(command: Command.downloadAttachment(attachmentId: fid)) }; return }   // F2b: an open tells the engine (the file is the owner's, never dropped); the page shows it at once
        guard loads[fid] == nil else { return }
        loads[fid] = .downloading
        let command = Command.downloadAttachment(attachmentId: fid)
        // `fixture fail-next download-attachment <reason>`: the test engine's refusal, taken as AppModel.perform takes it
        if m.host.kind == .fixture, let reason = FixtureFaults.take(FixtureFaults.op(of: command)) { loads[fid] = .failed(reason); return }
        // The ask runs off the main thread (the reader's pattern, Reader/ReaderListActions.swift:56-61): AppModel.perform would read the
        // inbox, the counts and the accounts again after it on the main thread, and a download changes none of them.
        let core = m.core, gen = generation
        Task.detached(priority: .userInitiated) {
            let why: String?
            do { _ = try core.run(command: command); why = nil }
            catch CoreError.Action(let f) { why = f.reasonWords }
            catch { why = "\(error)" }
            guard let why else { return }
            await MainActor.run { ThreadFileShelf.shared.refused(fid, why, gen) }
        }
    }

    private func refused(_ fileId: String, _ why: String, _ gen: Int) {
        guard gen == generation, case .downloading? = loads[fileId] else { return }
        loads[fileId] = .failed(why)
    }

    /// Try again on the failed page.
    func retry(_ index: Int, _ m: AppModel) -> Bool {
        guard let f = items?.first(where: { $0.index == index }), let fid = f.id, case .failed? = loads[fid] else { return false }
        loads[fid] = nil
        ask(index, m)
        return true
    }

    /// The thread stream's word about one file (main actor; only the ids and the enum cross from the stream).
    func transfer(_ fileId: String, _ mailId: String, _ t: AttachmentTransfer) {
        guard mailId == messageId else { return }
        switch t {
        case .onThisMac: landed.insert(fileId); read(mailId, AppModel.shared)   // the files changed: read them again
        case .failed(let why): landed.remove(fileId); loads[fileId] = .failed(why)
        case .downloading: loads[fileId] = .downloading
        case .notOnThisMac: break
        }
    }

    /// Whether the system's viewer says it can show the file (the socket's `can_show`; false off the iPhone).
    static func canShow(_ path: String?) -> Bool {
        #if os(iOS)
        guard let path else { return false }
        return QLPreviewController.canPreview(URL(fileURLWithPath: path) as NSURL)
        #else
        return false
        #endif
    }

    /// What the page of file `f` draws now.
    func shown(_ f: ThreadFileItem?) -> ThreadFileShown {
        guard let f else { return .downloading }
        if f.onDisk, let p = f.path { return .viewer(p) }
        if let fid = f.id, case .failed(let why)? = loads[fid] { return .failed(why) }
        return .downloading
    }
}

/// Receives the thread stream on any thread; only the transfer events pass, as ids and the Sendable enum.
final class ThreadFileSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        guard case .attachmentTransferChanged(let id, let mail, let transfer) = event else { return }
        Task { @MainActor in ThreadFileShelf.shared.transfer(id, mail, transfer) }
    }
}
