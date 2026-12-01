import Foundation
import Observation

/// The quick start's reads of the engine and the disk, all OFF the main thread (owner; a step change
/// is an operation). `load()` starts them when the quick start appears and again as each step appears, so a step draws what is already known;
/// a value that lands later updates its row. Until the first read lands, a row shows the drawing's own resting words (a paired Mac's model).
/// The three values the steps name:
/// - who sorts: the core's decision model (`decisionModel()`, the value AISettingsStore.syncDecision maps) and a paired Mac (`settings_sync/devices`,
///   what SettingsPhoneSync reads), plus Jev's stored key and a connected writing provider;
/// - the search model's state: MeaningModelStore.refresh (a disk read), followed on the main thread by MeaningLineModel.follow (memory only);
/// - step 8's writes: the mail folders (`reply/sources`) and the three commands, both in `applyReplies`.
@MainActor @Observable
final class WelcomeReads {
    static let shared = WelcomeReads()

    struct Snapshot: Sendable, Equatable {
        let engine: AISettingsStore.Engine
        let paired: Bool
        let jevStored: Bool
        let writing: Bool
    }

    /// nil until the first read lands
    private(set) var snapshot: Snapshot?
    /// how many reads have landed (the socket's row reads it)
    private(set) var landed = 0
    /// step 8: the choices were handed to the background writer (Continue), and its answer once it is back ("" while none, or the refusal's words)
    private(set) var repliesSent = false
    private(set) var repliesRefusal = ""
    @ObservationIgnored private var inFlight = false
    /// bumps on a reset: a read started before it lands into nothing
    @ObservationIgnored private var generation = 0
    /// A test copy may hold the read back (`iphone-welcome.test-hold-reads`) to show the screens before it lands; `-release-reads` lets it land.
    private(set) var held = false
    @ObservationIgnored private var pending: Snapshot?

    private init() {}

    func load() {
        guard !inFlight else { return }
        inFlight = true
        let box = WelcomeCoreBox(AppModel.shared.core), store = MeaningLineModel.shared.store, gen = generation
        Task.detached(priority: .userInitiated) {
            let s = WelcomeReads.read(box.core)
            _ = store.refresh()
            await MainActor.run { WelcomeReads.shared.land(s, gen) }
        }
    }

    private func land(_ s: Snapshot, _ gen: Int) {
        guard gen == generation else { return }   // started before a reset: its values are the old engine's
        inFlight = false
        if held { pending = s; return }
        snapshot = s; landed += 1
        MeaningLineModel.shared.follow()   // the store's state, already read: memory only
    }

    /// The engine's own model row: always listed and always connected (core/crates/engine/src/ai_settings.rs:56 `ON_DEVICE_ID`, :486), so it
    /// says nothing about a writing key. Step 7's "Writing and asking" reads a connected KEY provider only (r7: it read Connected with no key).
    nonisolated static let onDeviceProvider = "local"

    nonisolated static func read(_ core: WhooshCore) -> Snapshot {
        let engine: AISettingsStore.Engine
        switch core.decisionModel()?.provider {
        case .jev?: engine = .jev
        case .rules?: engine = .off
        default: engine = .local
        }
        let devices = core.state(path: "settings_sync/devices")
            .flatMap { try? JSONSerialization.jsonObject(with: Data($0.utf8), options: [.fragmentsAllowed]) as? [String] } ?? []
        return Snapshot(engine: engine, paired: !(devices.first ?? "").isEmpty, jevStored: core.state(path: "provider_credential/jev/stored") == "true",
                        writing: core.aiProviders().contains { $0.connected && $0.id != onDeviceProvider })
    }

    /// Step 8's Continue: the three choices, written as the Mac's RepliesStepModel.apply writes them (its own `plan`), the folder list and the
    /// commands off the main thread. The tap only takes the three values.
    func applyReplies(_ r: RepliesStepModel) {
        let draft = r.draft, search = r.search, voice = r.voice
        let box = WelcomeCoreBox(AppModel.shared.core)
        repliesSent = true; repliesRefusal = ""
        Task.detached(priority: .userInitiated) {
            let plan = RepliesStepModel.plan(draft: draft, search: search, voice: voice, folders: RepliesState.mailFolders(box.core))
            var failed = ""
            for w in plan where failed.isEmpty {
                do { _ = try box.core.run(command: w.command) } catch { failed = "\(error)" }
            }
            await MainActor.run { [failed] in WelcomeReads.shared.repliesRefusal = failed }
        }
    }

    func resetReplies() { repliesSent = false; repliesRefusal = "" }

    /// `fixture reset`: the test engine's state goes back to its defaults, so what was read is stale. The hold door is opened, the snapshot is
    /// forgotten (the rows show the claim-free words) and a fresh read starts off the main thread.
    func fixtureReset() {
        held = false; pending = nil; snapshot = nil
        generation += 1; inFlight = false
        load()
    }

    /// The test doors (registered only on a test copy): forget what was read and hold the next read back, or let it land.
    func holdForTest() { held = true; snapshot = nil; pending = nil }
    func releaseForTest() {
        held = false
        if let p = pending { pending = nil; snapshot = p; landed += 1; MeaningLineModel.shared.follow() } else { load() }
    }
}

/// The engine handed to a background task (the core is used from any thread, as AddAccountModel.validateThenAdd and RepliesStepModel do).
final class WelcomeCoreBox: @unchecked Sendable {
    let core: WhooshCore
    init(_ core: WhooshCore) { self.core = core }
}
