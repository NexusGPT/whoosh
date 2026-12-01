#if os(iOS)
import Foundation
import Observation
import UIKit

/// UNIT IX1a (the lead's order of 29 Nov 12:17; the owner, 09:56; his phone gained
/// 224 mails in 52 s on screen and none in 21 minutes off screen): the phone's watch over the engine's meaning index. It repairs the stop, not the pace:
/// - THE CLEAN STOP: at the app's resignation (it may leave the screen), inside a background task: the indexer held, the mail in hand ended, the
///   meaning index written and its chunks marked (`indexCommitNow`), so nothing is embedded again and no GPU work starts after it (iOS refuses GPU work
///   in the background). At the return: the hold released (`holdIndexForApp(held: false)`); a hold by heat or Low Power Mode stays the engine's.
/// - THE PHONE'S RULES, said once at the launch: no rest after an index step unless the owner just acted (form e); Low Power Mode holds the
///   background as heat does, read at launch and at each change (form c: no battery floor, no battery read).
/// - THE STATE, read at each move and once a minute while the index works (the Search page need not be open): its word for the card's note
///   (PhoneIndexState) and ONE log line per state change through the door the per-minute limit cannot drop, else at most one a minute.
/// Numbers and code words only in the log: never a mail's text, an id or an address.
@MainActor
final class PhoneIndexWatch {
    static let shared = PhoneIndexWatch()
    nonisolated static let engine = DispatchQueue(label: "whoosh.index-watch", qos: .utility)
    nonisolated(unsafe) private static var installed = false
    nonisolated private static let installLock = NSLock()
    private var leaving = false
    private var leaveWord = "background"   // BG4: what the last leave got (background_run, background_refused, background), for the card's note
    private var minute: Timer?
    private var last: (word: String, at: Date, indexed: UInt64)?
    private var lineAt: Date?

    /// Once, from BackgroundWork.start at the launch (the feature's launch hook): the engine told the rules, the system's notices watched on the
    /// main queue.
    nonisolated static func install() {
        let first = installLock.withLock { () -> Bool in defer { installed = true }; return !installed }
        guard first else { return }
        engine.async { setIndexRestAfterActsOnly(on: true); setLowPowerMode(on: ProcessInfo.processInfo.isLowPowerModeEnabled) }
        let center = NotificationCenter.default
        _ = center.addObserver(forName: .NSProcessInfoPowerStateDidChange, object: nil, queue: .main) { _ in
            engine.async { setLowPowerMode(on: ProcessInfo.processInfo.isLowPowerModeEnabled) }
            MainActor.assumeIsolated { PhoneIndexWatch.shared.readNow() }
        }
        _ = center.addObserver(forName: UIApplication.willResignActiveNotification, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { PhoneIndexWatch.shared.leave() }
        }
        _ = center.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { PhoneIndexWatch.shared.back() }
        }
        DispatchQueue.main.async { MainActor.assumeIsolated { PhoneIndexWatch.shared.everyMinute() } }
        DispatchQueue.main.async { MainActor.assumeIsolated { if UIApplication.shared.applicationState == .active { PhoneIndexPace.shared.active() } } }   // IX1: a launch already active
    }

    /// The app may leave the screen: the clean stop inside a background task the system grants, then the state read (where=leave).
    private func leave() {
        leaving = true
        PhoneIndexPace.shared.left()   // IX1: the pace line once, its read before the stop's commit on the same queue
        minute?.invalidate(); minute = nil
        let behind = SAIIndexCount.shared.figures.map { $0.messages > 0 && ($0.indexed < $0.messages || $0.bodies < $0.messages) } ?? false
        if behind { PhoneIndexTasks.askCharger() }   // IX1b (ii)
        let continued = PhoneIndexRun.shared.running ? "running" : behind ? (SAIIndexCount.shared.figures.map { PhoneIndexRun.shared.askAtLeave($0) } ?? "not_asked") : "not_asked"   // BG2: the run asked; the stop below holds until it begins
        leaveWord = continued == "asked_ok" || continued == "running" ? "background_run" : continued == "asked_refused" ? "background_refused" : "background"
        PhoneActLog.emit("ui: index leave charger=\(behind ? PhoneIndexTasks.chargerAnswer : "not_needed") continued=\(continued) stop=\(PhoneIndexRun.shared.running ? "no" : "yes")", always: true)   // BG1: what the leave did
        // IX1b (i): a continued run goes on off screen (no hold, no stop); its steps on the CPU when iOS gave it no GPU
        if PhoneIndexRun.shared.running { device(); readNow(); return }
        let task = PhoneIndexStop()
        task.id = UIApplication.shared.beginBackgroundTask(withName: "whoosh.index-stop") { MainActor.assumeIsolated { task.end() } }   // the expiry: on the main thread
        readNow()
        Self.engine.async {
            _ = indexCommitNow(withinMs: UInt64(WhooshConstants.INDEX_STOP_WAIT_MS))   // the ledger's row (the lead's correction 3)
            DispatchQueue.main.async { MainActor.assumeIsolated { task.end() } }
        }
    }

    /// The app is on screen again: the hold released, the state read, the minute's read again. THE RETURN DURING THE STOP (the lead's correction 2):
    /// the release goes on the same serial queue as the stop, so it runs after `indexCommitNow` returns (at most INDEX_STOP_WAIT_MS later) and its
    /// hold never outlives the release; the stop's wait never runs on the main thread (no `sync`, the engine calls only inside `engine.async`).
    private func back() {
        leaving = false
        PhoneIndexPace.shared.active()   // IX1: the pace line in 5 s, then each minute while the index is behind
        leaveWord = "background"   // BG4: the leave's word ends at the return
        device()   // on screen: the GPU again
        Self.engine.async { holdIndexForApp(held: false) }
        readNow()
        everyMinute()
    }

    /// IX1b: the forward passes on the CPU while off screen in a run iOS gave no GPU (the charger's, or a continued one without it); else the GPU.
    func device() {
        let off = leaving || UIApplication.shared.applicationState == .background
        PhoneIndexDevice.cpu = off && PhoneIndexRun.shared.running && !PhoneIndexRun.shared.gpu
    }

    private func everyMinute() {
        guard minute == nil, !leaving else { return }
        minute = Timer.scheduledTimer(withTimeInterval: 60, repeats: true) { _ in MainActor.assumeIsolated { PhoneIndexWatch.shared.tick() } }
    }

    /// The minute's read while the index works; at N = M the timer ends (a move starts it again).
    private func tick() {
        if let f = SAIIndexCount.shared.figures, f.messages > 0, f.indexed >= f.messages { minute?.invalidate(); minute = nil; return }
        readNow()
    }

    private func readNow() { SAIIndexCount.shared.read(wait: false, watch: true) }

    /// SAIIndexCount landed a read (the page's or this watch's): the engine's pause word read off the main thread, then the word and the line.
    func landed(_ f: SAIIndexFigures) {
        let core = AppModel.shared.core
        Self.engine.async {
            let pause = core.state(path: "background/pause")
            DispatchQueue.main.async { MainActor.assumeIsolated { PhoneIndexWatch.shared.said(f, pause: pause) } }
        }
    }

    private func said(_ f: SAIIndexFigures, pause: String?) {
        let held = (pause ?? "null").replacingOccurrences(of: "\"", with: "")
        PhoneIndexRun.shared.progressed(f)   // IX1b: a run's progress and its end at N = M
        let run = PhoneIndexRun.shared.place
        let word = { let w = Self.word(f, ready: MeaningLineModel.shared.state.isReady, held: held, leaving: leaving && run != "charger"); return w == "background" ? leaveWord : w }()   // BG4: a continued run off screen says the leave's word; a charger run its own
        PhoneIndexState.shared.take(word)
        let now = Date()
        let changed = last?.word != word
        guard changed || lineAt.map({ now.timeIntervalSince($0) >= 60 }) ?? true else { return }
        let minutes = last.map { now.timeIntervalSince($0.at) / 60 } ?? 0
        let rate = minutes > 0 ? Int((Double(f.indexed) - Double(last?.indexed ?? f.indexed)) / minutes) : 0
        let line = "ui: index state=\(word) ready=\(f.indexed) of=\(f.messages) bodies=\(f.bodies) held_by=\(held == "null" ? "none" : held) rate_per_min=\(rate) where=\(run ?? (leaving ? "leave" : "screen")) on=\(PhoneIndexDevice.cpu ? "cpu" : "gpu") gpu_refused=\(PhoneIndexRun.shared.gpuRefused) model=\(MeaningLineModel.shared.state.key)"
        last = (word, now, f.indexed); lineAt = now
        if changed { PhoneActLog.emit(line, always: true) } else { PhoneActLog.searchRest(line) }   // a state change is never dropped by the minute's limit
    }

    /// The index's state word: what holds it, in the order it holds (the card's note and the log line's `state=`).
    static func word(_ f: SAIIndexFigures, ready: Bool, held: String, leaving: Bool) -> String {
        guard ready else { return "no_model" }
        if f.messages == 0 { return "no_mail" }
        if f.indexed >= f.messages { return "done" }
        if leaving { return "background" }
        switch held {
        case "heat": return "heat"
        case "low_power": return "low_power"
        case "held", "battery": return "held"
        default: break   // "owner_active" quiets the crawl only; "null": nothing holds
        }
        return f.indexed >= f.bodies ? "no_body" : "working"
    }
}

/// The state word the Index card's note reads (observed: a new word draws the card's leaf again, nothing else).
@MainActor @Observable
final class PhoneIndexState {
    static let shared = PhoneIndexState()
    private(set) var word = "working"
    func take(_ w: String) { if w != word { word = w } }
}

/// The clean stop's background task, ended once (by the stop's end or by the system's expiry, whichever comes first).
@MainActor
final class PhoneIndexStop {
    var id = UIBackgroundTaskIdentifier.invalid
    func end() {
        guard id != .invalid else { return }
        UIApplication.shared.endBackgroundTask(id)
        id = .invalid
    }
}
#endif
