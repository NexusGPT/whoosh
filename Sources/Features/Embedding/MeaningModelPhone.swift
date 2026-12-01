#if os(iOS)
import Foundation
import Network
import UIKit

/// UNIT M1 (the lead's order of 27 Nov 11:3x; the owner; his phone held a part of 916.6 MB of the 1,489 MB model since
/// 24 Nov with no marker, so every launch read "not downloaded" and the search said "0 related"). The phone's keeper of the search model's download:
/// - M1.1 a download the owner did not cancel continues by itself: at the launch, at each return to the foreground and at the network's return, from the
///   part on disk (FileFetcher's range); one at a time (the store's own flag); after a try that did not end ready, the next is spaced 5 s, 30 s, then
///   every 5 minutes.
/// - M1.3 by itself on Wi-Fi only: a try nobody tapped for starts only on a path neither expensive nor constrained (NWPathMonitor); a tap starts on any
///   network (MeaningModelStore.startInBackground, never called here).
/// - M1.6 the facts (served by SearchPhoneJob.facts) and ONE ui.log line per try's end: codes and numbers only.
/// What it leaves uncovered (M1.7): the transfer while iOS keeps the app suspended (a background session), a cellular-only phone (it waits for a tap),
/// and the index's hold on battery (the engine's rule).
final class MeaningModelPhone: @unchecked Sendable {
    static let shared = MeaningModelPhone()
    /// Seconds before the next try after one that did not end ready: the first, the second, then every one after.
    static let spacing: [Double] = [5, 30, 300]

    private let lock = NSLock()
    private let queue = DispatchQueue(label: "whoosh.meaning-model.keeper", qos: .utility)
    private let monitor = NWPathMonitor()
    private var store: MeaningModelStore?
    private var started = false
    private var cheap = false
    private var word = "none"
    private var tries = 0
    private var failedInRow = 0
    private var scheduled = false
    private var saidWaiting = false

    /// The launch (MeaningModelStore.resumeIfInterrupted's phone path): the path watched, the foreground watched, a first try.
    @discardableResult
    func start(_ s: MeaningModelStore) -> Bool {
        let first = lock.withLock { () -> Bool in
            guard !started else { return false }
            started = true; store = s
            return true
        }
        guard first else { return false }
        monitor.pathUpdateHandler = { [weak self] p in self?.pathChanged(p) }
        monitor.start(queue: queue)
        _ = NotificationCenter.default.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: nil) { [weak self] _ in
            self?.attempt()
        }
        return attempt()
    }

    /// The network's path: cheap when satisfied and neither expensive nor constrained. A path that turns cheap is the network's return: a try.
    private func pathChanged(_ p: NWPath) {
        let now = p.status == .satisfied && !p.isExpensive && !p.isConstrained
        let w = p.status != .satisfied ? "none" : p.usesInterfaceType(.cellular) && !p.usesInterfaceType(.wifi) ? "cellular" : "wifi"
        let turned = lock.withLock { () -> Bool in
            let was = cheap
            cheap = now; word = w
            if now { saidWaiting = false }
            return now && !was
        }
        if turned { attempt() }
    }

    /// One try nobody tapped for, when one is wanted (the store decides: the marker or a part, not ready, none running).
    @discardableResult
    func attempt() -> Bool {
        guard let s = lock.withLock({ store }) else { return false }
        let cheap = lock.withLock { self.cheap }
        return s.continueIfWanted(allowed: cheap)
    }

    /// The store refused a wanted try for the path: said once per path (end=waiting).
    func refused(got: Int64, of: Int64) {
        let say = lock.withLock { () -> Bool in defer { saidWaiting = true }; return !saidWaiting }
        if say { line(end: "waiting", got: got, of: of) }
    }

    func tryStarted() { lock.withLock { tries += 1 } }

    /// A try ended: its line, and the next try spaced unless it ended ready or by the owner's Cancel.
    func tryEnded(_ result: ModelInstallState, cancelled: Bool, got: Int64, of: Int64) {
        let end: String
        switch result {
        case .ready: end = "ready"
        case .failed, .corrupt: end = "failed"
        default: end = "stopped"
        }
        line(end: cancelled ? "stopped" : end, got: got, of: of)
        guard end != "ready", !cancelled else { lock.withLock { failedInRow = 0 }; return }
        let wait = lock.withLock { () -> Double? in
            guard !scheduled else { return nil }
            scheduled = true
            defer { failedInRow += 1 }
            return Self.spacing[min(failedInRow, Self.spacing.count - 1)]
        }
        guard let wait else { return }
        queue.asyncAfter(deadline: .now() + wait) { [weak self] in
            guard let self else { return }
            self.lock.withLock { self.scheduled = false }
            self.attempt()
        }
    }

    private func line(end: String, got: Int64, of: Int64) {
        let (n, word) = lock.withLock { (tries, word) }
        let text = "ui: model try=\(n) got=\(got) of=\(of) end=\(end) path=\(word)"
        DispatchQueue.main.async { MainActor.assumeIsolated { PhoneActLog.searchRest(text) } }   // the log's one writer (unit Q1)
    }

    /// M1.5: a wanted download waits for a path it may take by itself (the search's words say so, with the tap's door).
    var waitingForWifi: Bool {
        guard let s = lock.withLock({ store }), s.wanted, !s.state.isDownloading, !s.state.isReady else { return false }
        return !lock.withLock { cheap }
    }

    /// M1.6: the facts rows iphone-search.state serves.
    var facts: [String: Any] {
        let s = lock.withLock { store } ?? MeaningModelStore.shared
        let st = s.state
        var got: Int64 = 0, total: Int64 = s.spec.totalBytes
        if case .downloading(let r, let t) = st { got = r; if t > 0 { total = t } } else if st.isReady { got = total }
        let (n, w) = lock.withLock { (tries, word) }
        return ["model_state": waitingForWifi ? "waiting" : st.key, "model_got": got, "model_total": total, "model_wanted": s.wanted, "model_tries": n, "model_path": w]
    }
}
#endif
