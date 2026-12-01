import Foundation
#if os(iOS)
import ActivityKit
#endif

/// What the socket reads about the activities. It reads the SYSTEM's own list (`Activity.activities`), never the controller's table, so
/// a check sees what the phone holds: two activities for one send, or one left running after Undo, show here.
@MainActor
enum LiveActivityPhoneProbe {
    static func activities() -> [ControlRow] {
        #if os(iOS)
        let now = Date()
        let held = Activity<SendCountdownAttributes>.activities.filter { $0.activityState == .active || $0.activityState == .stale }
        return held.enumerated().map { (i, a) -> ControlRow in
            let s = a.content.state
            return ["ax": "\(LiveActivityPhoneIds.activity).\(i)", "outbox_id": a.attributes.outboxId, "phase": s.phase.rawValue,
                    "total_seconds": s.totalSeconds, "seconds_left": max(0, Int(s.endsAt.timeIntervalSince(now).rounded(.up))),
                    "ends_in_s": s.endsAt.timeIntervalSince(now), "heading": s.heading, "unit": s.unit, "recipient": s.recipient, "undo_word": s.undoWord,
                    "stale": a.activityState == .stale]
        }
        #else
        return []
        #endif
    }

    /// The tap on the activity's Undo pill, as the pill's intent makes it: the same notification, naming the first running activity's send.
    /// False when no activity runs (a tap on nothing).
    static func tapUndo() -> Bool {
        #if os(iOS)
        guard let first = Activity<SendCountdownAttributes>.activities.first(where: { $0.activityState == .active || $0.activityState == .stale }) else { return false }
        NotificationCenter.default.post(name: Notification.Name(SendCountdownSignal.undo), object: nil,
                                        userInfo: [SendCountdownSignal.outboxKey: first.attributes.outboxId])
        return true
        #else
        return false
        #endif
    }

    static func status() -> [ControlRow] {
        #if os(iOS)
        return [["ax": LiveActivityPhoneIds.status, "enabled": ActivityAuthorizationInfo().areActivitiesEnabled]]
        #else
        return [["ax": LiveActivityPhoneIds.status, "enabled": false]]
        #endif
    }

    /// The state the preview host draws, so a check can set the picture's words and number against the catalogue and the constant.
    static func preview() -> [ControlRow] {
        #if os(iOS)
        guard let sample = LiveActivityPhonePreviewSample.current else { return [] }
        let s = sample.undo
        return [["ax": LiveActivityPhoneIds.previewLock, "phase": s.phase.rawValue, "total_seconds": s.totalSeconds,
                 "seconds_left": sample.secondsLeft, "heading": s.heading, "unit": s.unit, "recipient": s.recipient, "undo_word": s.undoWord,
                 "waiting_heading": sample.waiting.heading, "waiting_line": sample.waiting.recipient]]
        #else
        return []
        #endif
    }
}
