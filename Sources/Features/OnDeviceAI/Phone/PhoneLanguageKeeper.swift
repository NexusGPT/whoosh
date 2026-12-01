#if os(iOS)
import Foundation
import Network
import UIKit

/// UNIT LM1 S1: the keeper of the language model's download, in the search model's form (MeaningModelPhone, unit M1):
/// - a download the app lost (parts on disk, not ready, not paused or cancelled by the owner) continues by itself: at the launch, at each return
///   to the foreground and when the network turns cheap, from the part on disk (FileFetcher's range); after a try that did not end ready, the next
///   is spaced 5 s, 30 s, then every 5 minutes;
/// - by itself on a cheap path only (satisfied, neither expensive nor constrained); a tap starts on any network (PhoneLanguageModel.download);
/// - the owner's Pause is kept (PhoneLanguageModel.ownerPaused): no try while it stands;
/// - ONE ui.log line per try's end, codes and numbers only, written whole inside the log door's call (the scan's log-line form):
///   `ui: lm try=<n> got=<bytes> of=<bytes> end=<ready|failed|stopped> path=<wifi|cellular|none>`.
/// What it leaves uncovered: the transfer while iOS keeps the app suspended (a background session, not in this unit).
final class PhoneLanguageKeeper: @unchecked Sendable {
    static let shared = PhoneLanguageKeeper()
    /// Seconds before the next try after one that did not end ready: the first, the second, then every one after (MeaningModelPhone.spacing).
    static let spacing: [Double] = [5, 30, 300]

    private let lock = NSLock()
    private let queue = DispatchQueue(label: "whoosh.language-model.keeper", qos: .utility)
    private let monitor = NWPathMonitor()
    private var started = false
    private var cheap = false
    private var word = "none"
    private var tries = 0
    private var failedInRow = 0
    private var scheduled = false

    /// The launch (PhoneLanguageModel.launch): the path watched, the foreground watched, a first try.
    func start() {
        let first = lock.withLock { () -> Bool in
            guard !started else { return false }
            started = true
            return true
        }
        guard first else { return }
        monitor.pathUpdateHandler = { [weak self] p in self?.pathChanged(p) }
        monitor.start(queue: queue)
        _ = NotificationCenter.default.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: nil) { [weak self] _ in
            self?.attempt()
        }
        attempt()
    }

    /// The network's path: cheap when satisfied and neither expensive nor constrained. A path that turns cheap is the network's return: a try.
    private func pathChanged(_ p: NWPath) {
        let now = p.status == .satisfied && !p.isExpensive && !p.isConstrained
        let w = p.status != .satisfied ? "none" : p.usesInterfaceType(.cellular) && !p.usesInterfaceType(.wifi) ? "cellular" : "wifi"
        let turned = lock.withLock { () -> Bool in
            let was = cheap
            cheap = now; word = w
            return now && !was
        }
        if turned { attempt() }
    }

    /// One try nobody tapped for, when the model wants one (PhoneLanguageModel decides on the main actor).
    func attempt() {
        let allowed = lock.withLock { cheap }
        DispatchQueue.main.async { MainActor.assumeIsolated { _ = PhoneLanguageModel.shared.continueIfWanted(allowed: allowed) } }
    }

    /// A try begins (a tap or the keeper's own): counted for its line.
    func tryStarted() { lock.withLock { tries += 1 } }

    /// A try ended: its line, and the next try spaced unless it ended ready or the owner stopped it (Pause, Cancel, Remove).
    func tryEnded(_ result: ModelInstallState, byOwner: Bool) {
        let (end, got, of): (String, Int64, Int64) = {
            switch result {
            case .ready(let b): return ("ready", b, b)
            case .paused(let r, let t), .downloading(let r, let t): return ("stopped", r, t)
            default: return (byOwner ? "stopped" : "failed", 0, 0)
            }
        }()
        let (n, w) = lock.withLock { (tries, word) }
        DispatchQueue.main.async { MainActor.assumeIsolated { PhoneActLog.searchRest("ui: lm try=\(n) got=\(got) of=\(of) end=\(end) path=\(w)") } }   // the log's one writer (unit Q1)
        guard !result.isReady, !byOwner else { lock.withLock { failedInRow = 0 }; return }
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
}
#endif
