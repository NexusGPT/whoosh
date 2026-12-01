import Foundation

/// The one store for the search model, shaped like `LayaModelStore`: notDownloaded, downloading(received, total), ready, failed(sentence).
/// It reuses `ModelInstaller` (resumable, SHA-256 against the pinned spec, free-space check): that installer already knew this spec
/// (`MlxModelSpec.embeddingGemma2`), but nothing ever started it.
///  - the state is `downloading(0, total)` the moment `download()` is called, before the first byte;
///  - while a file arrives the bytes are read every `tickNs` (250 ms) from what is on disk (finished files plus the `.part` of the file in flight);
///  - one download at a time; a read during a download answers with the progress; a failure keeps its sentence until the next try;
///  - `cancel()` stops the running download: the file in flight is thrown away, the state is `notDownloaded` on the call, and no launch restarts it;
///  - when the download ends ready, `onReady` runs (the app hands the model to the engine without a relaunch).
public final class MeaningModelStore: @unchecked Sendable {
    public static let tickNs: UInt64 = 250_000_000
    public static let shared = MeaningModelStore(rig: .current(), onReady: { BackgroundWork.recheckModel() })
    /// Posted (object: the store, any thread, on the next turn of the main queue) each time the state CHANGES, whoever started the download:
    /// every surface that shows the search model follows it and nothing polls. While nothing downloads the store is silent: its only timer
    /// lives inside `download()`. Only a change is announced (a listener that reads the state again must not wake itself).
    public static let didChange = Notification.Name("whoosh.meaning.download")

    public let spec: MlxModelSpec
    public let directory: URL
    private let blocked: String?
    private let installer: ModelInstaller
    private let tick: UInt64
    private let onReady: @Sendable () -> Void
    private let lock = NSLock()
    private var _state: MeaningModelState = .notDownloaded
    private var _running = false
    private var _cancelled = false   // Cancel was pressed on the download that runs now; cleared when the next one begins
    #if os(iOS)
    /// Unit M1.4: the kept failure's sentence as read from disk once (nil: not read yet; .some(nil): none kept).
    private var keptRead: String?? = nil
    #endif

    public init(rig: MeaningModelRig, tickNs: UInt64 = MeaningModelStore.tickNs, onReady: @escaping @Sendable () -> Void = {}) {
        spec = rig.spec; directory = rig.directory; blocked = rig.blocked; tick = tickNs; self.onReady = onReady
        installer = ModelInstaller(spec: rig.spec, directory: rig.directory)
        _ = refresh()
    }

    public var state: MeaningModelState { lock.withLock { _state } }
    private func set(_ s: MeaningModelState) {
        let changed = lock.withLock { () -> Bool in let c = _state != s; _state = s; return c }
        #if os(iOS)
        if case .failed(let why) = s { keepSentence(why) }   // unit M1.4: the sentence stays across launches
        #endif
        if changed { announce() }
    }
    /// A figure of the running download. Never written once Cancel was pressed (the flag and the state share the lock): a figure cannot land
    /// after the "not on this Mac" that Cancel wrote.
    private func setProgress(_ s: MeaningModelState) {
        let changed = lock.withLock { () -> Bool in guard !_cancelled else { return false }; let c = _state != s; _state = s; return c }
        if changed { announce() }
    }
    private func announce() { DispatchQueue.main.async { NotificationCenter.default.post(name: Self.didChange, object: self) } }
    private func begin() -> Bool { lock.withLock { if _running { return false }; _running = true; _cancelled = false; return true } }
    private var cancelled: Bool { lock.withLock { _cancelled } }
    private func end() { lock.withLock { _running = false } }

    /// Reads the disk: ready only when the installer's manifest lists every file at its size. While a download runs, the progress.
    @discardableResult
    public func refresh() -> MeaningModelState {
        let (running, stopping) = lock.withLock { (_running, _cancelled) }
        if running {
            if stopping { return state }   // Cancel was pressed and the connection is closing: the row already says "not on this Mac"
            // A download is going (started by any surface): never "not downloaded". Between its start and its first state, the bytes on disk.
            let now = state
            if case .notDownloaded = now { setProgress(.downloading(received: ModelDisk.bytesOnDisk(spec, in: directory), total: spec.totalBytes)); return state }
            return now
        }
        if ModelDisk.isReady(spec, in: directory) { let s = MeaningModelState.ready(bytes: spec.totalBytes); set(s); return s }
        if case .failed = state { return state }   // the sentence that says why stays until the next try
        #if os(iOS)
        if let why = keptSentence() { let s = MeaningModelState.failed(reason: why); set(s); return s }   // unit M1.4: why it stopped, kept across launches
        #endif
        set(.notDownloaded); return .notDownloaded
    }

    /// Downloads what is missing. Returns .ready or .failed; call again to retry. A second call during a download starts nothing.
    @discardableResult
    public func download() async -> MeaningModelState {
        guard begin() else { return state }
        defer { end() }
        return await run()
    }

    /// The body of a download, with the one-at-a-time flag already taken (`download()` or `resumeIfInterrupted()`).
    private func run() async -> MeaningModelState {
        if let why = blocked { let s = MeaningModelState.failed(reason: why); set(s); return s }
        if ModelDisk.isReady(spec, in: directory) { markWanted(false); let s = MeaningModelState.ready(bytes: spec.totalBytes); set(s); return s }
        if cancelled { set(.notDownloaded); return .notDownloaded }   // Cancel came before the first request: nothing is asked
        #if os(iOS)
        clearKept(); MeaningModelPhone.shared.tryStarted()   // unit M1.4: the kept sentence goes at the try's start; M1.6: the try counted
        #endif
        setProgress(.downloading(received: ModelDisk.bytesOnDisk(spec, in: directory), total: spec.totalBytes))   // the click shows at once
        markWanted(true)                  // a quit from here on leaves the marker: the next launch continues (resumeIfInterrupted)
        let watch = Task { [weak self] in
            var last: Int64 = -1
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: self?.tick ?? MeaningModelStore.tickNs)
                guard let self, !Task.isCancelled else { return }
                // Cancel is asked of the installer again on every tick until it has stopped: a Cancel that came before the installer had begun
                // is forgotten by it (its start clears the request), and the figures of a download being stopped are never shown.
                if self.cancelled { self.installer.cancel(); continue }
                let got = ModelDisk.bytesOnDisk(self.spec, in: self.directory)
                if got != last { last = got; self.setProgress(.downloading(received: got, total: self.spec.totalBytes)) }
            }
        }
        let result = await installer.start()
        watch.cancel()
        #if os(iOS)
        // unit M1.1: only "ready" and the owner's Cancel end the want; a failure or a stop keeps the marker, so the next try continues from the part
        if cancelled || ModelDisk.isReady(spec, in: directory) { markWanted(false) }
        MeaningModelPhone.shared.tryEnded(result, cancelled: cancelled, got: ModelDisk.bytesOnDisk(spec, in: directory), of: spec.totalBytes)
        #else
        markWanted(false)                 // ended (ready, refused or stopped): only a quit in the middle leaves the marker
        #endif
        if cancelled, !ModelDisk.isReady(spec, in: directory) {
            // the owner pressed Cancel: not a failure. Nothing half-written stays (the installer is idle now: its cancel only deletes a part
            // a stop left behind), and the row offers Download again.
            installer.cancel()
            set(.notDownloaded); return .notDownloaded
        }
        switch result {
        case .ready:
            let s = MeaningModelState.ready(bytes: spec.totalBytes); set(s); onReady(); return s
        case .failed(let why), .corrupt(let why):
            let s = MeaningModelState.failed(reason: Words.text("Could not download the search model. %@ The file was %@.", why, unfinishedFile()))
            set(s); return s
        default:   // paused, or stopped by something other than this store's Cancel (handled above)
            let s = MeaningModelState.failed(reason: Words.text("The search model download stopped. Tap Retry."))
            set(s); return s
        }
    }

    /// The Download or Retry button: starts the download off the main thread and returns at once. False when nothing can start (ready, one is
    /// running, or a cancelled one is still closing its connection). The one-at-a-time flag is taken HERE, before the return, and the state reads
    /// "downloading": a Cancel pressed right after the click finds a download to stop (taken inside the task, it found none and the download ran).
    @discardableResult
    public func startInBackground() -> Bool {
        let s = refresh()
        guard s.button != nil, begin() else { return false }
        // a test copy with no loopback address never reads "downloading": its refusal is the first state after the click
        if blocked == nil { set(.downloading(received: ModelDisk.bytesOnDisk(spec, in: directory), total: spec.totalBytes)) }
        #if os(iOS)
        recordCancel(false)   // unit M1.2: a tap wants the model again; a Cancel recorded before is forgotten
        #endif
        Task.detached(priority: .utility) { [self] in _ = await run(); end() }
        return true
    }

    /// The Cancel button: stops the running download for every surface that shows it. The file in flight is thrown away (files already whole
    /// stay), the state is `notDownloaded` on the call, and the marker goes when the download has stopped, so no launch continues it.
    /// False when no download runs, or Cancel was already pressed on this one.
    @discardableResult
    public func cancel() -> Bool {
        let asked = lock.withLock { () -> Bool in
            guard _running, !_cancelled else { return false }
            _cancelled = true; _state = .notDownloaded; return true   // the row changes on the click, not when the connection has closed
        }
        guard asked else { return false }
        installer.cancel()
        #if os(iOS)
        recordCancel(true)   // unit M1.2: a cancelled download is never taken up again by itself
        #endif
        announce()
        return true
    }

    /// The marker of a download in flight, beside the model's files (a name the installer's manifest never lists). Written when a download starts,
    /// removed when it ends in any way; still there at launch means the app quit while it ran. A download that ended (ready, a refusal, or a stop
    /// the owner asked for) leaves no marker, so it is never restarted by itself: the owner's Retry starts it again.
    private var marker: URL { directory.appendingPathComponent(".download-in-flight") }
    private func markWanted(_ on: Bool) {
        if on {
            try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            FileManager.default.createFile(atPath: marker.path, contents: Data())
        } else {
            try? FileManager.default.removeItem(at: marker)
        }
    }

    /// At launch: a download the app quit in the middle of (the marker is there, the model is not ready) continues by itself, under the same rules as
    /// a click (a test copy's loopback-only refusal, the installer's free space and checksum checks). The line reads "downloading" at once, with the
    /// bytes already on disk, before the first frame. False when nothing was interrupted, the model is ready, or a download already runs.
    @discardableResult
    public func resumeIfInterrupted() -> Bool {
        #if os(iOS)
        PhoneLanguageModel.launchAtStart()   // UNIT LM1: the language model's keeper, at the same launch (returns at once: the main actor's task)
        return MeaningModelPhone.shared.start(self)   // unit M1: the phone's keeper continues a wanted download at the launch, the foreground and the network
        #else
        guard FileManager.default.fileExists(atPath: marker.path), !ModelDisk.isReady(spec, in: directory), begin() else { return false }
        set(.downloading(received: ModelDisk.bytesOnDisk(spec, in: directory), total: spec.totalBytes))
        Task.detached(priority: .utility) { [self] in _ = await run(); end() }
        return true
        #endif
    }

    /// The first file not on disk at its size: the one a failure was about.
    private func unfinishedFile() -> String {
        spec.files.first { ModelDisk.size(of: directory.appendingPathComponent($0.path)) != $0.bytes }?.path ?? spec.files.last?.path ?? ""
    }
}

#if os(iOS)
/// UNIT M1 (the phone only; the Mac's paths above are as they were): a wanted download continues by itself (MeaningModelPhone), a part on disk is a
/// download the owner started, a Cancel is recorded, the failure's sentence is kept beside the model's files.
extension MeaningModelStore {
    /// The marker of a wanted download is on disk.
    var wanted: Bool { FileManager.default.fileExists(atPath: marker.path) }
    private var cancelRecord: URL { directory.appendingPathComponent(".download-cancelled") }
    private var keptFile: URL { directory.appendingPathComponent(".download-stopped") }

    /// M1.1 to M1.3: one try nobody tapped for, when the download is wanted and not ready, none runs, and `allowed` (the path is cheap).
    @discardableResult
    public func continueIfWanted(allowed: Bool) -> Bool {
        adoptPart()
        guard wanted, !ModelDisk.isReady(spec, in: directory) else { return false }
        guard allowed else { MeaningModelPhone.shared.refused(got: ModelDisk.bytesOnDisk(spec, in: directory), of: spec.totalBytes); return false }
        guard begin() else { return false }
        if blocked == nil { set(.downloading(received: ModelDisk.bytesOnDisk(spec, in: directory), total: spec.totalBytes)) }
        Task.detached(priority: .utility) { [self] in _ = await run(); end() }
        return true
    }

    /// M1.2: a part of a model file with no marker and no recorded Cancel is a download the owner started: the marker is written.
    func adoptPart() {
        guard !wanted, !FileManager.default.fileExists(atPath: cancelRecord.path), !ModelDisk.isReady(spec, in: directory) else { return }
        let part = spec.files.contains { FileManager.default.fileExists(atPath: directory.appendingPathComponent($0.path + ".part").path) }
        if part { markWanted(true) }
    }

    /// M1.2: the owner's Cancel, on disk (true), or forgotten by a tap (false).
    func recordCancel(_ on: Bool) {
        if on {
            try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            FileManager.default.createFile(atPath: cancelRecord.path, contents: Data())
        } else {
            try? FileManager.default.removeItem(at: cancelRecord)
        }
    }

    /// M1.4: the kept sentence, read from disk once.
    func keptSentence() -> String? {
        if let read = lock.withLock({ keptRead }) { return read }
        let text = (try? String(contentsOf: keptFile, encoding: .utf8)).flatMap { $0.isEmpty ? nil : $0 }
        lock.withLock { keptRead = .some(text) }
        return text
    }

    func keepSentence(_ why: String) {
        guard keptSentence() != why else { return }
        try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try? why.write(to: keptFile, atomically: true, encoding: .utf8)
        lock.withLock { keptRead = .some(why) }
    }

    func clearKept() {
        try? FileManager.default.removeItem(at: keptFile)
        lock.withLock { keptRead = .some(nil) }
    }
}
#endif
