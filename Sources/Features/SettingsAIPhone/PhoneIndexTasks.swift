#if os(iOS)
import BackgroundTasks
import Foundation
import Observation
import SwiftUI
import UIKit

/// UNIT IX1b (the lead's order of 29 Nov 12:52; the owner, 11:35): the meaning index off screen, in two
/// tasks the system grants. Every API name below is read from the iOS SDK on this Mac (BackgroundTasks.framework/Headers, BGTask.h,
/// BGTaskRequest.h, BGTaskScheduler.h; copy: _captures/index-pace/sdk-bgtasks.txt), never from memory:
/// - THE CONTINUED TASK (iOS 26 or later), started by his tap on the Index card: `BGContinuedProcessingTaskRequest`, strategy `.fail`, the GPU
///   asked only when `BGTaskScheduler.supportedResources` offers it; a `.gpu` request is refused without its entitlement (BGTaskRequest.h), so a
///   refused one is submitted again with no resource (CPU steps). The task reports its progress (BGTask.h: it must); iOS draws it.
/// - THE CHARGER TASK at night: `BGProcessingTaskRequest`, `requiresExternalPower` and `requiresNetworkConnectivity` (the body download in the same
///   run), asked at each move off screen while the index or the download is not done; CPU steps.
/// - In both: the expiry, the system's memory warning and the work's end commit and hold the index (`indexCommitNow`), then the task ends.
/// Both identifiers are registered at the launch (the app delegate), before the launch ends, once each (BGTaskScheduler.h: a second registration
/// ends the app).
public enum PhoneIndexTasks {
    /// Info.plist's BGTaskSchedulerPermittedIdentifiers holds the charger's identifier and `io.nexus.whoosh.index.continued.*` (the wildcard the
    /// SDK asks for a continued task); this is the one identifier submitted under it.
    nonisolated static let charger = "io.nexus.whoosh.index.charger"
    nonisolated static let continued = "io.nexus.whoosh.index.continued.run"
    @MainActor static var chargerAnswer = "not_asked"   // BG1: the last charger ask's answer (ok or BGTaskScheduler's code word), for the leave line

    /// The app delegate's one call (WhooshPhoneApp.swift), at the launch: both launch handlers, on the main queue.
    @MainActor public static func register() {
        _ = BGTaskScheduler.shared.register(forTaskWithIdentifier: charger, using: .main) { task in
            MainActor.assumeIsolated { PhoneIndexRun.shared.begin(task, place: "charger", gpu: false) }
        }
        if #available(iOS 26, *) {
            _ = BGTaskScheduler.shared.register(forTaskWithIdentifier: continued, using: .main) { task in
                MainActor.assumeIsolated { PhoneIndexRun.shared.begin(task, place: "continued", gpu: PhoneIndexRun.shared.askedGPU) }
            }
        }
    }

    /// At each move off screen while the index or the body download is not done: the night's run asked (a newer ask replaces an older one).
    @MainActor static func askCharger() {
        let r = BGProcessingTaskRequest(identifier: charger)
        r.requiresExternalPower = true
        r.requiresNetworkConnectivity = true
        do { try BGTaskScheduler.shared.submit(r); chargerAnswer = "ok" } catch { chargerAnswer = PhoneIndexRun.codeWord(error) }   // BG1: the answer, written by the leave line
    }
}

/// Where the forward passes run: the CPU while a run off screen has no GPU (GemmaEmbedder reads it before each embedding, on its own thread).
enum PhoneIndexDevice {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var onCPU = false
    static var cpu: Bool {
        get { lock.withLock { onCPU } }
        set { lock.withLock { onCPU = newValue } }
    }
}

/// The run in hand (one at a time) and the card's key, observed by the card's leaf only.
@MainActor @Observable
final class PhoneIndexRun {
    static let shared = PhoneIndexRun()
    enum Key: Equatable { case offer, running, refused }
    private(set) var key = Key.offer
    @ObservationIgnored private(set) var place: String?
    @ObservationIgnored private(set) var gpu = true
    @ObservationIgnored private(set) var askedGPU = false; @ObservationIgnored var goonBox: CGRect = .zero   // BG3: the key's drawn box (goon_box)
    /// The first submit's refusal when it asked the GPU (its code word, for the log line), else none.
    @ObservationIgnored private(set) var gpuRefused = "none"
    /// What the last press asked: "gpu", "cpu", or "none" before a press (served on the Search row as `goon_asked`).
    @ObservationIgnored private(set) var asked = "none"
    @ObservationIgnored private var task: BGTask?
    @ObservationIgnored private var timer: Timer?
    @ObservationIgnored private var memory: NSObjectProtocol?
    @ObservationIgnored var endBy = "expiry"; @ObservationIgnored private var began: (at: Date, ready: UInt64)?   // BG1: why a run ended, when it began and at which count
    static func say(_ s: String) { PhoneActLog.emit("ui: index task " + s, always: true) }; static var appWord: String { let s = UIApplication.shared.applicationState; return s == .active ? "active" : s == .inactive ? "inactive" : "background" }   // BG1: one door for the task lines (never dropped)

    /// His tap on "Go on in the background": the continued task submitted, with the GPU when the system offers it, else (or when that is refused) without.
    @available(iOS 26, *)
    func goOn(_ f: SAIIndexFigures) {
        guard key != .running, PhoneIndexState.shared.word != "low_power" else { return }   // IX2b: no run that Low Power Mode would hold at zero
        let r = BGContinuedProcessingTaskRequest(identifier: PhoneIndexTasks.continued, title: Words.text("Indexing your mail"),
                                                 subtitle: SettingsAIPhoneWords.mailsReady(IndexProgress.number(Int(f.indexed)), IndexProgress.number(Int(f.messages))))
        r.strategy = .fail
        let offered = BGTaskScheduler.supportedResources.contains(.gpu)
        if CorePlace.onRig { askedGPU = offered; asked = offered ? "gpu" : "cpu"; key = .running; return }   // a test copy cannot submit: the press is recorded
        if offered { r.requiredResources = .gpu }
        do {
            try BGTaskScheduler.shared.submit(r); askedGPU = offered; asked = offered ? "gpu" : "cpu"; key = .running; Self.say("ask=continued.run gpu_asked=\(offered ? 1 : 0) answer=ok")
        } catch {
            Self.say("ask=continued.run gpu_asked=\(offered ? 1 : 0) answer=\(Self.codeWord(error))")   // without the entitlement a `.gpu` request is refused (BGTaskRequest.h): the same request once more, with no resource
            guard offered else { key = .refused; return }
            gpuRefused = Self.codeWord(error)
            r.requiredResources = []
            do { try BGTaskScheduler.shared.submit(r); askedGPU = false; asked = "cpu"; key = .running; Self.say("retry=cpu answer=ok") } catch { key = .refused; Self.say("retry=cpu answer=\(Self.codeWord(error))") }
        }
    }

    /// BG2 (the lead's ruling of 1 Dec, choice 1): the leave asks the key's own run (at willResignActive, the app still in front); a refusal puts the key back
    func askAtLeave(_ f: SAIIndexFigures) -> String { guard #available(iOS 26, *), !CorePlace.onRig, PhoneIndexState.shared.word != "low_power" else { return "not_asked" }; if key == .running { return "running" }; let was = key; goOn(f); if key == .running { return "asked_ok" }; key = was; return "asked_refused" }

    /// The system started a run: the index released, the steps on the CPU off screen without the GPU, the progress read every 10 s.
    func begin(_ t: BGTask, place p: String, gpu g: Bool) {
        if task != nil { t.setTaskCompleted(success: false); return }   // one run at a time
        task = t; place = p; gpu = g
        if p == "continued" { key = .running }
        BackgroundWork.start()   // a launch in the background: the engine's conditions and the model's hand-over (idempotent)
        t.expirationHandler = { DispatchQueue.main.async { MainActor.assumeIsolated { PhoneIndexRun.shared.end(success: false) } } }
        memory = NotificationCenter.default.addObserver(forName: UIApplication.didReceiveMemoryWarningNotification, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated { PhoneIndexRun.shared.endBy = "memory" }   // BG1: the end line's word (the queue is the main one)
            PhoneIndexWatch.engine.async { holdIndexForApp(held: true) }   // IX2b: no new step loads the model again
            Task { @MainActor in _ = await MeaningSearch.unloadNow(); PhoneIndexRun.shared.end(success: false) }   // (e) + IX2b: the model out, then commit, hold, end (already on the main actor: no assumeIsolated in an async block)
        }
        PhoneIndexWatch.shared.device(); began = (Date(), SAIIndexCount.shared.figures?.indexed ?? 0); endBy = "expiry"; Self.say("begin place=\(p) gpu=\(g ? 1 : 0) on=\(PhoneIndexDevice.cpu ? "cpu" : "gpu") app=\(Self.appWord)")
        PhoneIndexWatch.engine.async { holdIndexForApp(held: false) }
        timer = Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { _ in
            MainActor.assumeIsolated { SAIIndexCount.shared.read(wait: false, watch: true) }
        }
        SAIIndexCount.shared.read(wait: false, watch: true)
    }

    /// A read landed while a run is in hand: its progress (the continued task must report it), and its end at N = M.
    func progressed(_ f: SAIIndexFigures) {
        guard let t = task else { return }
        if #available(iOS 26, *), let c = t as? BGContinuedProcessingTask {
            c.progress.totalUnitCount = Int64(f.messages)
            c.progress.completedUnitCount = Int64(min(f.indexed, f.messages))
        }
        if f.messages > 0, f.indexed >= f.messages, place == "continued" || f.bodies >= f.messages { end(success: true) }
    }

    /// The run's end (the work done, the expiry, the memory warning): the index committed and held, then the task completed, once.
    func end(success: Bool) {
        guard let t = task else { return }
        let by = success ? "done" : endBy; let now = SAIIndexCount.shared.figures?.indexed ?? 0; let ran = began.map { Int(Date().timeIntervalSince($0.at)) } ?? -1; let mails = began.map { Int(now) - Int($0.ready) } ?? -1; Self.say("end place=\(place ?? "none") success=\(success ? 1 : 0) by=\(by) ran_s=\(ran) mails=\(mails) ready=\(now)"); began = nil   // BG1
        task = nil; place = nil
        timer?.invalidate(); timer = nil
        if let m = memory { NotificationCenter.default.removeObserver(m) }; memory = nil
        if key == .running { key = .offer }
        PhoneIndexWatch.shared.device()
        let done = PhoneIndexTaskBox(t)
        let active = UIApplication.shared.applicationState == .active   // IX2b: a run ending on screen leaves no app hold
        PhoneIndexWatch.engine.async {
            _ = indexCommitNow(withinMs: UInt64(WhooshConstants.INDEX_STOP_WAIT_MS))
            if active { holdIndexForApp(held: false) }
            DispatchQueue.main.async { done.task.setTaskCompleted(success: success) }
        }
    }

    var running: Bool { task != nil }

    /// The key's click (SettingsAIPhoneClicks): a press while N < M on iOS 26 or later, as the drawn key's; false when no key is drawn.
    func press() -> Bool {
        guard #available(iOS 26, *), let f = SAIIndexCount.shared.figures, f.messages > 0, f.indexed < f.messages, key != .running, PhoneIndexState.shared.word != "low_power" else { return false }
        goOn(f)
        return true
    }

    /// The Search row's fields (SettingsAIPhoneProbeReplies.search): the key's state and what the press asked.
    var fields: [String: Any] { ["goon": key == .running ? "running" : key == .refused ? "refused" : "offer", "goon_asked": asked, "goon_box": key == .running || goonBox == .zero ? [Double]() : [Double(goonBox.minX), Double(goonBox.minY), Double(goonBox.width), Double(goonBox.height)]] }

    /// BGTaskScheduler.Error's code as a word (BGTaskScheduler.h: 1 unavailable, 2 too many pending, 3 not permitted, 4 not now).
    static func codeWord(_ e: Error) -> String {
        switch (e as NSError).code {
        case 1: return "unavailable"
        case 2: return "too_many"
        case 3: return "not_permitted"
        case 4: return "not_now"
        default: return "other"
        }
    }
}

/// A task handed across the engine's queue (BGTask is not Sendable; it is only completed, on the main queue).
final class PhoneIndexTaskBox: @unchecked Sendable {
    let task: BGTask
    init(_ t: BGTask) { task = t }
}

/// The Index card's key under the bar (the lead's design, 12:52 (d)): each state a sentence, never faded.
@available(iOS 26, *)
struct PhoneIndexGoOn: View {
    let figures: SAIIndexFigures
    private let run = PhoneIndexRun.shared
    var body: some View {
        let offered = PhoneIndexState.shared.word != "low_power"   // IX2b: under Low Power Mode the card's note alone (a `where` binds one pattern: on each)
        switch run.key {
        case .running:
            Text(Words.text("Indexing in the background.")).phoneText(SAIType.note).foregroundStyle(WhooshPalette.secondaryLabel)
                .accessibilityIdentifier("iphone-settings-ai.search.index.goon")
        case .offer where offered, .refused where offered:
            Button { run.goOn(figures); PhoneTouchRecord.acted() } label: {
                Text(run.key == .refused ? Words.text("iOS cannot start it now. Try again later.") : Words.text("Go on in the background"))
                    .phoneText(SAIType.note).foregroundStyle(WhooshPalette.accent).frame(maxWidth: .infinity, minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle()).padding(.vertical, -(PhoneMetrics.roundButton - SAIType.note.lineHeight) / 2)   // BG3: the card's width, 44 tall, the words where drawn
            }
            .buttonStyle(.plain).whooshAx("iphone-settings-ai.search.index.goon").onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneIndexRun.shared.goonBox = $0 }.onDisappear { PhoneIndexRun.shared.goonBox = .zero }
        default: EmptyView()
        }
    }
}
#endif
