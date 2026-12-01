#if os(iOS)
import Foundation
import Observation

/// UNIT LM1 S1 (the lead's order of 29 Nov 2026 13:06; the owner on 23 Nov): the iPhone's own language model, the Mac's pinned spec (`MlxModelSpec.qwen25`) fetched by the Mac's installer
/// (`ModelInstaller`: size and SHA-256 per file, pause, resume, cancel) into the app's Models folder. The page and the provider line read `state`;
/// every act changes state on the tap's turn and leaves the disk and the network to a detached task. The owner's Pause is kept across launches
/// (a marker file in the model's folder), so the keeper continues only a download the app lost, never one the owner paused.
/// Step S2: the engine is handed `PhoneLanguageLocal` (Apple Intelligence first, else the downloaded model) exactly while one of the two can answer
/// (`handOver`, after each state change); None otherwise.
@MainActor @Observable
final class PhoneLanguageModel {
    static let shared = PhoneLanguageModel()
    nonisolated static let spec = MlxModelSpec.qwen25
    nonisolated static let markerName = ".paused-by-owner"

    private(set) var state: ModelInstallState = .notInstalled
    /// The owner pressed Pause and has not resumed, cancelled or removed since (read from the marker at launch).
    private(set) var ownerPaused = false
    /// Apple Intelligence can answer on this iPhone (read at launch, off the main thread: AppleIntelligenceBackend.availability).
    private(set) var appleReady = false
    /// The Apple card's one line: that it writes reply drafts here, or why not (AppleReason's sentence, the phone's form).
    private(set) var appleWords = ""
    /// The spec the installer fetches: the pinned one, or a test rig's fixture (RigFixture, never on the owner's copy).
    private(set) var shownSpec: MlxModelSpec = PhoneLanguageModel.spec
    @ObservationIgnored private var installer: ModelInstaller?
    @ObservationIgnored private var apple: (any TextBackend)?
    @ObservationIgnored private var local: PhoneLanguageLocal?
    @ObservationIgnored private var launched = false

    private init() {}

    /// At launch (MeaningModelStore.resumeIfInterrupted, the models' resume at the launch, on the main thread): it returns at once; the installer is
    /// made in its own detached task (it reads the disk), then the keeper starts. Called from there only.
    func launch() {
        guard !launched else { return }
        launched = true
        Task.detached(priority: .utility) {
            PhoneModelTurn.shared.watch()   // S3a: the system's memory warning lets both models go
            let made = Self.makeInstaller()
            let paused = Self.hasMarker(made.directory)
            let apple = PhoneLanguageLocal.apple()
            let says = apple.availability()
            await PhoneLanguageModel.shared.meet(apple, ready: says.isReady, words: says.isReady ? SAIPhoneModelWords.appleWrites : says.words)
            await PhoneLanguageModel.shared.adopt(made, ownerPaused: paused)
            PhoneLanguageKeeper.shared.start()
        }
    }

    /// The launch's door from a nonisolated caller (MeaningModelStore.resumeIfInterrupted, as MeaningModelPhone.start is called there): it returns
    /// at once and asks the main actor for `launch()`, which starts once (`launched`).
    nonisolated static func launchAtStart() { Task { @MainActor in PhoneLanguageModel.shared.launch() } }

    // MARK: the acts (the drawn control and the socket's click call the same one; each answers false when its state does not offer it)

    @discardableResult
    func download() -> Bool {
        guard installer != nil, !state.isBusy, !state.isReady else { return false }
        begin()
        return true
    }

    @discardableResult
    func resume() -> Bool {
        guard case .paused = state else { return false }
        return download()
    }

    @discardableResult
    func retry() -> Bool {
        switch state {
        case .failed, .corrupt: return download()
        default: return false
        }
    }

    @discardableResult
    func pause() -> Bool {
        guard case .downloading = state, let i = installer else { return false }
        ownerPaused = true
        Task.detached(priority: .utility) { Self.setMarker(i.directory, true); i.pause() }
        return true
    }

    @discardableResult
    func cancel() -> Bool {
        guard let i = installer else { return false }
        switch state {
        case .downloading, .paused, .verifying: break
        default: return false
        }
        ownerPaused = false
        Task.detached(priority: .utility) { Self.setMarker(i.directory, false); i.cancel() }
        return true
    }

    /// "Remove from this iPhone": the files, their parts, the manifest, the marker and the folder (ModelInstaller.remove).
    @discardableResult
    func remove() -> Bool {
        guard let i = installer else { return false }
        switch state {
        case .ready, .failed, .corrupt: break
        default: return false
        }
        ownerPaused = false
        Task.detached(priority: .utility) { i.remove() }
        return true
    }

    /// The keeper's try: a download the owner did not pause or cancel (parts on disk, not ready), on a path the keeper allows. True when one starts.
    func continueIfWanted(allowed: Bool) -> Bool {
        guard allowed, installer != nil, !ownerPaused, case .paused = state else { return false }
        begin()
        return true
    }

    // MARK: inside

    private func begin() {
        guard let current = installer else { return }
        ownerPaused = false
        PhoneLanguageKeeper.shared.tryStarted()
        Task.detached(priority: .utility) {
            Self.setMarker(current.directory, false)
            var i = current
            if let rig = RigFixture.load(), rig.spec != current.spec || rig.directory != current.directory {   // a test rig re-points the fetch (as OnDeviceSetup.install)
                i = ModelInstaller(spec: rig.spec, directory: rig.directory)
                await PhoneLanguageModel.shared.adopt(i, ownerPaused: false)
            }
            let end = await i.start()
            let stopped = await PhoneLanguageModel.shared.ownerStopped
            PhoneLanguageKeeper.shared.tryEnded(end, byOwner: stopped)
        }
    }

    private var ownerStopped: Bool { ownerPaused || state == .notInstalled }

    private func meet(_ backend: any TextBackend, ready: Bool, words: String) {
        apple = backend; appleReady = ready; appleWords = words
    }

    private func adopt(_ i: ModelInstaller, ownerPaused paused: Bool) {
        installer = i
        shownSpec = i.spec
        ownerPaused = paused
        state = i.state
        local = apple.map { PhoneLanguageLocal(installer: i, apple: $0) }
        i.onChange = { s in Task { @MainActor in let m = PhoneLanguageModel.shared; m.state = s; m.handOver() } }
        handOver()
    }

    /// The engine's model for the Writer's on-demand jobs: this iPhone's while Apple Intelligence or the downloaded model can answer, else none
    /// (the engine then keeps its refusal, and the reply's words say where to download). One mutex write in the engine: no wait on this turn.
    private func handOver() {
        setWriterLocalModel(model: (appleReady || state.isReady) ? local : nil)
    }

    /// The model can answer here now (Apple Intelligence or the downloaded model): the reply's words and the Writer's choice read it.
    var canAnswer: Bool { appleReady || state.isReady }

    nonisolated private static func makeInstaller() -> ModelInstaller {
        if let rig = RigFixture.load() { return ModelInstaller(spec: rig.spec, directory: rig.directory) }
        return ModelInstaller(spec: spec, directory: ModelInstaller.defaultDirectory(for: spec))
    }

    nonisolated private static func hasMarker(_ dir: URL) -> Bool {
        FileManager.default.fileExists(atPath: dir.appendingPathComponent(markerName).path)
    }

    nonisolated private static func setMarker(_ dir: URL, _ on: Bool) {
        let url = dir.appendingPathComponent(markerName)
        if on {
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            FileManager.default.createFile(atPath: url.path, contents: Data())
        } else {
            try? FileManager.default.removeItem(at: url)
        }
    }
}
#endif
