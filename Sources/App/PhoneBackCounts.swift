import SwiftUI

/// THE BACK SWIPE's rule and its counts (PhoneBackSwipe draws on them; the row `iphone-root.stack` serves them, on every platform).
@MainActor
enum PhoneBackCounts {
    /// Served on `iphone-root.stack`: pops begun by a finger, and how each ended (a half swipe that returned is `back_cancelled`).
    static var started = 0
    static var cancelled = 0
    static var finished = 0
    /// The lead's finger run of 21 Nov (5080e2973: no pop ever began, the counters 0): what decides it without a guess. `hooked`: the one
    /// stack's navigation controller was found; `asked`: how many times a pop recognizer asked to begin; `refusedWhy`: the last refusal
    /// ("" when the last ask was granted); `live`: the recognizers' state now (whose delegate, enabled), filled on the phone.
    static var hooked = false
    static var asked = 0
    static var refusedWhy = "never asked"
    /// The lead's second finger run (dd54b4c3a): granted asks that never began. `lastRecognizer`: "edge" or "content", the last to ask;
    /// `granted`: asks answered yes (granted − started: lost to another gesture); `rivals`: the other
    /// recognizers the last pop was weighed against (their class names), so the next run names what it lost to.
    static var lastRecognizer = ""
    static var granted = 0
    static var rivals: [String] = []
    /// Where the last asking finger started, from the stack's leading edge (points): the list's edge rule reads it.
    static var startX: Double = -1
    /// UNIT T1.1, T1.6: the back asked while a page arrived, kept for the arrival's end (one at most), and the counts since the launch: kept,
    /// done at the arrival's end, refused there by the live rule.
    static var lateAsk: (contentPop: Bool, startX: Double)?
    static var lateKept = 0
    static var lateDone = 0
    static var lateRefused = 0
    static var live: @MainActor () -> [String: Any] = { [:] }
    /// The surfaces whose lines have their own sideways swipe: there the back starts at the leading edge only.
    static let lineSwipeSurfaces: Set<String> = ["iphone-inbox"]

    /// Why a finger's pop may not begin now ("": it may). `contentPop`: the recognizer that starts anywhere on the content.
    /// `startX`: where the finger started from the stack's leading edge. On a list whose lines swipe, the pop is granted only from inside the
    /// swipes part's own edge guard (SwipeMetrics.edgeGuard, where the row yields): Apple Mail's edge rule, by the one recognizer (the lead, 13:2x).
    static func refusal(depth: Int, contentPop: Bool, startX: CGFloat = 0) -> String {
        let nav = PhoneRouter.shared.nav
        if depth <= 1 { return "depth" }
        if nav.sheet != nil { return "sheet" }
        // UNIT KS1-D (the lead's s844: a swipe back on the reply landed on the list): a cover (the reply) is drawn ON the page it covers, so the
        // system's pop would take that page, the mail, with it. No pop begins under a cover; the back is the cover's own way out (`ask`)
        if PhoneCover.isCover(nav.top) { return "cover" }
        if let t = coverClosedAt, Date().timeIntervalSince(t) < PhoneFrameMotion.pushSeconds { return "cover-closed" }   // the same touch's other recognizer
        // unit B1: the search refuses a pop only while it is the top screen (drawn in place in the inbox, its own back is phoneInPlaceBack);
        // a page pushed over it (a found mail) is judged below as every pushed page
        if nav.searching, PhoneCover.stacked(nav.path).last == .inbox { return "search-in-place" }
        guard let top = PhoneCover.stacked(nav.path).last else { return "no-top" }
        if PhoneRegistry.holds(top) { return "held" }
        if contentPop, lineSwipeSurfaces.contains(top.surfaceName), startX > SwipeMetrics.edgeGuard { return "line-swipe-surface" }
        if sidePaneUnder(nav.path) { return "side-pane-under" }
        return ""
    }

    /// UNIT KS1-D: the back asked now, as the finger's recognizer asks it (PhoneBackSwipe's shouldBegin) and the test door plays it: the rule,
    /// and on a cover its own way out (its part's registered close: the reply's Cancel, the words kept as the mail's draft).
    static func ask(depth: Int, contentPop: Bool, startX: CGFloat) -> String {
        let why = refusal(depth: depth, contentPop: contentPop, startX: startX)
        if why == "cover" { closeCover() }
        return why
    }

    /// Each cover's way out at a back, by its surface (registered by its part); when it ran, so the same touch begins no pop after it.
    static var coverBack: [String: @MainActor () -> Bool] = [:]
    private(set) static var coverClosedAt: Date?
    static func closeCover() {
        guard let top = PhoneRouter.shared.nav.top, let close = coverBack[top.surfaceName] else { return }
        coverClosedAt = Date()
        _ = close()
    }

    /// THE TWO PANES (the lead, the opened Duo's film o4 on 2da45e552: a swipe on the mail slid it off over a second "All inboxes" in the right
    /// pane, the foot still the mail's): the side pane draws the list, so the mail's pane has nothing behind it. A pop that would show the
    /// stack's root, or a screen the side pane draws (PhonePanes.pane), never begins. The reply's cover on top keeps its own back (o3).
    static func sidePaneUnder(_ path: [PhoneRoute]) -> Bool {
        guard PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes, !PhoneCover.isCover(path.last) else { return false }
        let pages = PhoneCover.stacked(path)
        guard pages.count >= 2 else { return true }
        return PhonePanes.pane(of: pages[pages.count - 2].surfaceName) != "mail"
    }

    /// The row's fields (`iphone-root.stack`).
    static func row() -> [String: Any] {
        var r: [String: Any] = ["back_started": started, "back_cancelled": cancelled, "back_finished": finished, "back_hook": hooked,
                                "back_asked": asked, "back_refused_why": refusedWhy, "back_last_recognizer": lastRecognizer, "back_granted": granted,
                                "back_failed": max(0, granted - started), "back_rivals": rivals,
                                "back_start_x": startX, "back_late_kept": lateKept, "back_late_done": lateDone, "back_late_refused": lateRefused]
        for (k, v) in PhoneBackFacts.row() { r[k] = v }   // G3: the stack's facts at every read, attached or not, and the last touch's answer
        for (k, v) in paneSurfaces() { r[k] = v }
        if PhoneSideStandIn.testCopy { r["side_asks"] = PhoneSideStandIn.asks }
        return r
    }

    /// What each pane shows (the lead's hinge tool reads them, 21 Nov): `right_surface` the stack's top page (the reply's cover is drawn on
    /// it, so the page under the cover), `left_surface` the side pane's on the two panes (the mail while a reply is open, the search's
    /// results, else the list; DuoPanesActs.left), "" on one screen.
    static func paneSurfaces() -> [String: Any] {
        let nav = PhoneRouter.shared.nav
        let pages = PhoneCover.stacked(nav.path)
        let right = pages.last.map { $0 == .inbox && nav.searching ? "iphone-search" : $0.surfaceName } ?? "iphone-mailboxes"
        guard PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes else { return ["left_surface": "", "right_surface": right] }
        let left = PhonePanes.sideSurface() ?? ["mail": "iphone-thread", "search": "iphone-search"][DuoPanesActs.left(AppModel.shared)] ?? "iphone-inbox"
        return ["left_surface": left, "right_surface": right]
    }
}

