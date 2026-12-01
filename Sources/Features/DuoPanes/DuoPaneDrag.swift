import SwiftUI
#if os(iOS)
import UIKit
#endif

/// UNIT D1a, THE UNFOLDED DUO'S DRAG, FLAT (the lead's figures, docs/design/boards/iphone-duo-drag-r1 "Flat"; the owner, 29 Nov 09:49): the
/// line between the list and the mail carries a grip (DuoPaneGrip); the list's edge sits under the finger, 1 to 1; the rest places are the
/// half (today's), the narrow list (300) and the mail in full screen (0, the rest "full", which IS Hide list: DuoPanesState.listHidden).
/// ONE store, read where the panes are laid (PhoneSideStack), never in the root's pass: while the finger moves only the two panes' frames run.
/// The boxes the frame reads in its body (the stack's box, the panes' boxes) are held while `moving` and written once at the rest.
@MainActor @Observable
final class DuoPaneDrag {
    static let shared = DuoPaneDrag()
    private init() {}

    /// The page's rule during the drag (the lead: "I measure both on the test Duo"): `live` re-wraps the mail under the finger; `rest` keeps the
    /// stack's half at its start width, drawn scaled to the room the finger leaves, and re-wraps once at the rest. A test copy's launch input
    /// `--duo-drag-rewrap live|rest`; `live` otherwise. Served `drag_rewrap`.
    enum Rewrap: String { case live, rest }
    static let rewrap: Rewrap = {
        #if os(macOS) || DEBUG
        let a = ProcessInfo.processInfo.arguments
        if let i = a.firstIndex(of: "--duo-drag-rewrap"), i + 1 < a.count, let r = Rewrap(rawValue: a[i + 1]) { return r }
        #endif
        return .live
    }()

    /// The rest the person left, kept across mails, unfolds and launches: "half", "narrow" or "full" (a word: the half follows the space).
    nonisolated static let restKey = "whoosh.duo.listRest"
    nonisolated static func kept() -> String { UserDefaults.standard.string(forKey: restKey) ?? "half" }

    /// The list's width while the finger moves and while the settle runs; nil at rest.
    private(set) var live: CGFloat?
    /// A finger on the grip, or its settle running: the boxes are held (`held`).
    private(set) var moving = false
    /// The narrow rest (300) kept; false: the half. The rest "full" is DuoPanesState.listHidden.
    private(set) var narrow = DuoPaneDrag.kept() == "narrow"
    /// The stack's box at the drag's start, handed while `moving` (PhoneSideStack's report of the stack's box reads it): nothing per frame.
    private(set) var stackHold: CGRect?
    @ObservationIgnored private(set) var moves = 0
    @ObservationIgnored private(set) var settles = 0
    @ObservationIgnored private var from: CGFloat = 0     // the width at the drag's start (the held boxes are this width's)
    @ObservationIgnored private var anchor: CGFloat = 0   // the width under the finger when it came down
    @ObservationIgnored private var last: CGFloat = 0
    @ObservationIgnored private var finger = false
    @ObservationIgnored private var seen: [String: CGRect] = [:]
    @ObservationIgnored private var kept: [String: @MainActor () -> Void] = [:]   // the door writes held (PhonePanes.holds), the latest per key
    @ObservationIgnored private(set) var doorCalls = 0
    /// The grip's box in global points (DuoPaneGrip): the app's in-place back swipe never starts there (PhoneBackSwipe).
    @ObservationIgnored var gripBox: CGRect = .null
    #if os(iOS)
    @ObservationIgnored private var tick: UIImpactFeedbackGenerator?
    #endif

    /// The drag stands on the two panes with no test band (O5: the band is the gap, the panes stand either side of it).
    func on(_ arrangement: String?) -> Bool { arrangement == PhoneArrangementRule.twoPanes && DuoFoldInputs.launch.band == nil }

    /// The list's half on the space the panes were given (DuoPanesSidePane.pane's own rule).
    var half: CGFloat {
        let app = DuoPanesLayout.app(DuoPanesState.shared.space)
        return DuoPanesLayout.widths(app, column: DuoPanesLayout.column(PhoneFrameState.shared.context)).list
    }
    private var restGap: CGFloat {
        let app = DuoPanesLayout.app(DuoPanesState.shared.space)
        return DuoPanesLayout.gap(nil, app: app.width, list: half, column: DuoPanesLayout.column(PhoneFrameState.shared.context))
    }

    // MARK: the layout's numbers (PhoneSideStack)
    /// The side pane's width the root lays for the arrangement's `rest` (the half, or 0 with the list hidden): the live width, else the kept rest.
    func size(_ rest: CGFloat, _ arrangement: String?) -> CGFloat {
        guard on(arrangement), rest > 0 else { return rest }
        return live ?? (narrow ? min(DuoDragRule.narrow, rest) : rest)
    }
    /// The stack's lead: the side's width, or (`rest` form) the width at the drag's start while the finger moves.
    func stackSide(_ rest: CGFloat, _ arrangement: String?) -> CGFloat? { Self.rewrap == .rest && moving && on(arrangement) ? from : nil }
    /// The room between: the rest's gap at the half, one hairline under it (the stack takes the room the list leaves).
    func gap(_ rest: CGFloat, _ gap: CGFloat, _ arrangement: String?) -> CGFloat {
        (stackSide(rest, arrangement) ?? size(rest, arrangement)) < rest - DuoDragRule.epsilon ? DuoPanesLayout.hairline : gap
    }
    /// `rest` form: the stack laid at its start width, drawn to the room the finger leaves (anchored at its top trailing corner).
    func stackScale(_ arrangement: String?) -> CGFloat {
        guard Self.rewrap == .rest, moving, on(arrangement), let live else { return 1 }
        let laid = stackWidth(from), drawn = stackWidth(live)
        return laid > 0 ? drawn / laid : 1
    }
    private func stackWidth(_ lead: CGFloat) -> CGFloat {
        DuoDragRule.stack(lead: lead, half: half, space: DuoPanesState.shared.space.width, gap: restGap, line: DuoPanesLayout.hairline,
                          cap: PhoneMetrics.duoClosedApp.width)
    }
    /// The frame's foot follows the stack's half while the finger moves (its box is held): the shift added to the rest's lead (DuoFootLead).
    var footShift: CGFloat {
        guard moving, let live else { return 0 }
        return stackWidth(from) - stackWidth(live)
    }
    /// The list pane's own width for a pane `w` wide (DuoPanesView's listPane): never under the narrow rest while the drag stands.
    func inner(_ w: CGFloat) -> CGFloat { live == nil && !narrow ? w : DuoDragRule.inner(w, half: half) }
    func slide(_ w: CGFloat) -> CGFloat { w - inner(w) }

    // MARK: the finger (DuoPaneGrip)
    func begin() {
        guard !finger else { return }
        finger = true
        if !moving {
            let hidden = DuoPanesState.shared.listHidden
            from = hidden ? 0 : size(half, PhoneArrangementRule.twoPanes)
            live = from; last = from; moving = true; moves = 0; doorCalls = 0
            stackHold = PhoneFrameState.shared.stackBox
            if hidden { DuoPanesState.shared.listHidden = false }   // the tab: the list comes back under the finger
        }
        anchor = live ?? from   // a settle caught by the finger goes on from where it stands
        #if os(iOS)
        // the tick prepared once at the drag's start, never under Reduce Motion
        tick = DuoPanesMotion.systemReducesMotion ? nil : UIImpactFeedbackGenerator(style: .light)
        tick?.prepare()
        #endif
    }

    func move(_ dx: CGFloat) {
        guard finger else { return }
        let w = DuoDragRule.clamp(anchor + dx, half: half)
        #if os(iOS)
        if DuoDragRule.crossed(last, w, places: DuoDragRule.places(half: half)) { tick?.impactOccurred() }   // one light tick at a rest place
        #endif
        last = w; moves &+= 1
        if live != w { live = w }
    }

    /// The finger left (or the system took the touch away: `velocity` 0): the nearest rest place from where a flick would end, in 240 ms, no
    /// bounce; Reduce Motion: a cut.
    func end(velocity: CGFloat) {
        guard finger else { return }
        finger = false
        let to = DuoDragRule.rest(at: last, velocity: velocity, places: DuoDragRule.places(half: half))
        let reduceMotion = DuoPanesMotion.systemReducesMotion
        if reduceMotion { live = to; rested(to); return }
        withAnimation(reduceMotion ? nil : Self.settleCurve) { live = to } completion: {
            DuoPaneDrag.shared.settled(to)
        }
    }
    /// Cancelled by the system, or the window lost (DuoPaneGrip): the hold ends at once on the nearest rest place, no settle.
    func lost() { if finger { drop() } }
    func drop() { guard moving else { return }; finger = false; rested(DuoDragRule.rest(at: last, velocity: 0, places: DuoDragRule.places(half: half))) }
    static let settleCurve = Animation.timingCurve(WhooshConstants.DUO_DRAG_EASE_X1, WhooshConstants.DUO_DRAG_EASE_Y1, WhooshConstants.DUO_DRAG_EASE_X2, WhooshConstants.DUO_DRAG_EASE_Y2, duration: DuoDragRule.settleSeconds)   // the figures' `ease`

    /// The settle's one completion: only when no finger caught it again.
    func settled(_ to: CGFloat) { if !finger, moving { rested(to) } }

    private func rested(_ to: CGFloat) {
        let panes = DuoPanesState.shared
        narrow = to > 0 && to < half - DuoDragRule.epsilon
        if to <= 0 { panes.sideMailboxes = false }
        panes.listHidden = to <= 0
        UserDefaults.standard.set(to <= 0 ? "full" : (narrow ? "narrow" : "half"), forKey: Self.restKey)
        moving = false; live = nil; stackHold = nil; settles &+= 1
        let replays = kept; kept = [:]
        for r in replays.values { r() }   // the held door writes, once, in this turn, before the rest's own boxes
        #if os(iOS)
        tick = nil
        #endif
        // the boxes held while the finger moved, written once
        if let b = seen["stack"] { PhoneFrameState.shared.setStackBox(b) }
        if let b = seen["list"] { panes.setList(b) }
        for (k, b) in seen where k.hasPrefix("pane:") { PhonePanes.shared.set(String(k.dropFirst("pane:".count)), b) }
    }

    /// The frame's door while a pane moves (PhonePanes.holds): true holds the write; `key` and `replay` keep its latest form, counted.
    func hold(_ key: String?, _ replay: (@MainActor () -> Void)?) -> Bool {
        guard moving else { return false }
        if let key, let replay { kept[key] = replay; doorCalls &+= 1 }
        return true
    }
    /// A box reported by the panes (the stack, the list pane, a pane's name): kept; true while `moving` (the report waits for the rest).
    func held(_ name: String, _ box: CGRect) -> Bool { seen[name] = box; return moving }

    // MARK: the key and the doors
    /// The column's Hide list key (DuoPanesActs.toggleList): Hide list is the rest "full", Show list the half.
    func keyed(hidden: Bool) {
        if !hidden { narrow = false }
        UserDefaults.standard.set(hidden ? "full" : "half", forKey: Self.restKey)
    }
    /// The fixture reset: the half again, nothing kept.
    func reset() { narrow = false; UserDefaults.standard.removeObject(forKey: Self.restKey) }
    /// The app's in-place back never starts on the grip (PhoneBackSwipe).
    func grips(_ p: CGPoint) -> Bool { gripBox.contains(p) }
    /// With the list gone, a drag from the screen's left edge brings the list back: the system's pop does not start there (PhoneBackSwipe).
    func tabOwns(_ startX: CGFloat) -> Bool {
        on(PhoneFrameState.shared.context.arrangement) && DuoPanesState.shared.listHidden && startX < DuoDragRule.grip
    }

    /// Served on `rows iphone-duo.panes` (DuoPanesFeature): the list's live or rest width, the rest's word, the drag's counts. The bodies per
    /// drag frame are `bodies_heavy` of `rows iphone-frame.loop` (PhoneBodies, read by no other file: FL303), read once before the drag.
    var fields: [String: Any] {
        let hidden = DuoPanesState.shared.listHidden
        return ["drag_on": on(PhoneFrameState.shared.context.arrangement),
                "drag_list_w": Double(live ?? (hidden ? 0 : size(half, PhoneArrangementRule.twoPanes))),
                "list_rest": hidden ? "full" : (narrow ? "narrow" : "half"), "drag_moving": moving, "drag_moves": moves,
                "drag_settles": settles, "drag_rewrap": Self.rewrap.rawValue, "drag_door_calls": doorCalls]
    }
}
