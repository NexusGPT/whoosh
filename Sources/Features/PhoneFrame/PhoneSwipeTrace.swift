import Foundation

/// UNIT KS1-A (the lead's order of 29 Nov 18:1x; films s1 and s6 of build 88bc028ba: on a finger's back swipe the side column mixed two screens'
/// keys, then lagged the page by several frames, and no served value said when the stack's path was written: PhoneFootTrace counts from the last
/// PRESS). A finger's back swipe, its moments with their ms from the pop's `began`: the lift (finished or cancelled), each write of the stack's
/// path the pace takes or drops (PhoneStackPace's note: `system-took`, `system-stale`, `system-behind`, `system-took-finger`,
/// `finger-reconciled`), the completion, and each change of the keys' owner (PhoneFrameKeys.footSurface). TEST COPIES ONLY
/// (PhoneSideStandIn.testCopy, as PhoneFootTrace): one swipe's record, begun anew at each `began`, closed one push's time after the completion
/// or a cancelled lift (so a later tap writes nothing in it). Served as `swipe_events` (PhoneFootTrace.fields). Phone code the Mac only compiles.
@MainActor
enum PhoneSwipeTrace {
    private(set) static var events: [(what: String, atMs: Double)] = []
    private static var start: Date?
    private static var open = false

    /// The pop began (PhoneBackSwipe's `began`).
    static func began() {
        guard PhoneSideStandIn.testCopy else { return }
        start = Date(); open = true; events = [("began", 0)]
    }

    static func event(_ what: String) {
        guard PhoneSideStandIn.testCopy, open, let start else { return }
        events.append((what, Date().timeIntervalSince(start) * 1000))
    }

    /// The finger lifted: finished or cancelled (the transition's own word). A cancelled pop's record closes one push's time later.
    static func lifted(finished: Bool) {
        event(finished ? "lifted-finished" : "lifted-cancelled")
        if !finished { close() }
    }

    /// A write of the stack's path the pace took or dropped, by its own word; the pace's other notes (a hand, a build) are not a swipe's moment.
    static func wrote(_ act: String) {
        guard act.hasPrefix("system-") || act.hasPrefix("finger-") else { return }
        event("write:" + act)
    }

    /// The pop's transition completed (the controller's depth is the truth, PhoneStackPace.fingerFinished).
    static func completed() { event("completed"); close() }

    /// The keys' owner changed (PhoneFrame's onChange of its footOf).
    static func owner(_ surface: String) { event("owner:" + surface) }

    /// The record closes one push's time later (PHONE_PUSH_MS): what the keys do in that time is still the swipe's.
    private static func close() {
        let mark = start
        DispatchQueue.main.asyncAfter(deadline: .now() + PhoneFrameMotion.pushSeconds) { if start == mark { open = false } }
    }

    /// `swipe_events`: [what, ms from the pop's began].
    static var rows: [[Any]] { events.map { [$0.what, $0.atMs] } }
}
