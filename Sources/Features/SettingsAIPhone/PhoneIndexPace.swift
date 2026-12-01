#if os(iOS)
import Foundation

/// UNIT IX1 (the lead's order of 30 Nov; the owner): the indexer says its state and its pace on the phone's log, with
/// the Settings page closed. ONE ui.log line, `ui: index pace <the engine's line> ready=<n> of=<n> bodies=<n> fg_s=<n>`: the engine's line is
/// `index/pace` (indexer.rs `pace_line`: numbers and code names only), the three figures are `reply/progress` summed (SAIIndexFigures), fg_s
/// the seconds on screen since the app became active. Written 5 s after the app becomes active, then every 60 s while it stays active and the
/// index is behind (ready under of), and once when the app leaves the screen. Both reads run on the index watch's serial queue, never on the
/// main thread; the main thread only joins the line and hands it to the log door (the door the minute's limit cannot drop).
@MainActor
final class PhoneIndexPace {
    static let shared = PhoneIndexPace()
    private var timer: Timer?
    private var activeAt: Date?

    /// The app became active (the watch's `back`, or its install at a launch that is already active): the first line in 5 s.
    func active() {
        guard activeAt == nil else { return }
        activeAt = Date()
        schedule(after: 5)
    }

    /// The app leaves the screen (the watch's `leave`): no timed line after this one.
    func left() {
        timer?.invalidate(); timer = nil
        write(fg: activeAt.map { Int(Date().timeIntervalSince($0)) } ?? 0)
        activeAt = nil
    }

    private func schedule(after s: TimeInterval) {
        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval: s, repeats: false) { _ in MainActor.assumeIsolated { PhoneIndexPace.shared.fire() } }
    }

    private func fire() {
        timer = nil
        guard let at = activeAt else { return }
        write(fg: Int(Date().timeIntervalSince(at)))
    }

    /// The engine's two reads off the main thread, on the queue of the watch's clean stop (a leave's read runs before the stop's commit).
    private func write(fg: Int) {
        let core = AppModel.shared.core
        PhoneIndexWatch.engine.async {
            let pace = Self.line(core.state(path: "index/pace"))
            let f = SAIIndexFigures.of(progress: core.state(path: "reply/progress"))
            DispatchQueue.main.async { MainActor.assumeIsolated { PhoneIndexPace.shared.said(pace, f, fg: fg) } }
        }
    }

    private func said(_ pace: String, _ f: SAIIndexFigures, fg: Int) {
        PhoneActLog.emit("ui: index pace \(pace) ready=\(f.indexed) of=\(f.messages) bodies=\(f.bodies) fg_s=\(fg)", always: true)
        if activeAt != nil, timer == nil, f.indexed < f.messages { schedule(after: 60) }   // on screen and behind: the next in a minute
    }

    /// The engine's answer is a JSON string; a core that does not serve the path (the test engine) says `state=unserved`.
    nonisolated static func line(_ raw: String?) -> String {
        guard let raw, let s = try? JSONSerialization.jsonObject(with: Data(raw.utf8), options: [.fragmentsAllowed]) as? String, !s.isEmpty else { return "state=unserved" }
        return s
    }
}
#endif
