import Observation
import SwiftUI

/// THE LINE OPENS (unit M1, the lead's design of 29 Nov 2026 for the owner's pick; docs/MOTION.md rule 12;
/// board docs/design/boards/iphone-motion-r1 section C). On the opened Duo, a list line tapped in the right half becomes the mail:
/// - ONE list travels: the list pane's own inbox, standing over the right half's list at rest (hidden by the pane's clip), goes to the left
///   pane in LINE_OPEN_MS on `listCurve`, uncut at the fold (the pane's clip lifted, the side pane drawn over the stack), its offset the
///   difference of the two lists' scroll view boxes. Mailboxes under it moves LINE_OPEN_MAILBOXES_SHIFT_PT toward the left edge, no shade.
/// - The right half: the stack pushes the mail QUIETLY (no system slide: PhoneStackPace.quietPush reads `quiet`), the page laid out whole from
///   the open's pass and seen through a clip opening from the lit line's drawn box (radius PhoneMetrics.currentRowRadius to 0), after
///   LINE_OPEN_CLIP_DELAY_MS, on `clipCurve`; inside it the selection ground turns to the paper over LINE_OPEN_WASH_MS and the page shows over
///   LINE_OPEN_CONTENT_MS from LINE_OPEN_CONTENT_DELAY_MS. The side column's keys cross-fade over LINE_OPEN_KEYS_MS (a transaction key).
/// - Back by a key: the route pops at once (quietly); ONE cover (the page's opaque ground) closes from the pane into the line's box in
///   LINE_CLOSE_MS while the list travels back over the fold. Back by the finger: the list and the clip follow the finger's share.
/// - Only transform, clip and opacity animate. No timer, no queue delay. One completion, the SETTLE, off the input path: it restores the clip,
///   the drawing order and removes the cover, only for the newest act's token. Reduce Motion: a cut. An open with no pending line: no clip.
@MainActor @Observable
final class DuoPanesLineOpen {
    static let shared = DuoPanesLineOpen()
    private init() {}

    enum Act: String { case none, open, close, swipe, fade }

    /// The two curves of the line's movement (the lead's figures), written once.
    static let listPoints = (0.2, 0.9, 0.25, 1.0)   // the list's travel (MOTION.md rule 12, figure 1)
    static let clipPoints = (0.3, 0.7, 0.2, 1.0)    // the mail's clip and Back's cover (MOTION.md rule 12, figures 3 and 5)
    static func listCurve(_ ms: Int) -> Animation { .timingCurve(listPoints.0, listPoints.1, listPoints.2, listPoints.3, duration: Double(ms) / 1000) }
    static func clipCurve(_ ms: Int) -> Animation { .timingCurve(clipPoints.0, clipPoints.1, clipPoints.2, clipPoints.3, duration: Double(ms) / 1000) }
    static var closeHalf: Double { Double(WhooshConstants.LINE_CLOSE_MS) / 2000 }   // the cover's fill turns over the closing's last half
    static var openMs: Int { WhooshConstants.LINE_OPEN_MS }
    static var closeMs: Int { WhooshConstants.LINE_CLOSE_MS }
    static var clipDelay: Double { Double(WhooshConstants.LINE_OPEN_CLIP_DELAY_MS) / 1000 }
    static var clipMs: Int { WhooshConstants.LINE_OPEN_MS - WhooshConstants.LINE_OPEN_CLIP_DELAY_MS }   // computed, no row
    static var shift: CGFloat { CGFloat(WhooshConstants.LINE_OPEN_MAILBOXES_SHIFT_PT) }

    // MARK: the state the views read
    /// The act running (served `line_open`).
    var act: Act = .none
    /// The list's travel: 0 standing over the right half's list, 1 in the left pane.
    var travel: CGFloat = 0
    /// While an act runs: the pane's clip lifted and the side pane drawn over the stack.
    var lifted = false
    /// The right half's place against the left pane's: the difference of the two lists' scroll view boxes (global points).
    var place: CGSize = .zero
    /// The mail page's opening (DuoLineOpenPage): bumped once per open; the page animates its own copy to it.
    var openGen = 0
    /// Back by a key: the cover drawn over the right half (on), and its closing (bumped when the line's box is known).
    private(set) var coverOn = false
    var coverGen = 0
    /// Back: the current line of the left list publishes its box (InboxPhoneCurrentRow), asked once per close or swipe.
    var wantsLine = false
    var lineAsk = 0
    /// The place a list is asked to take (a scroll rest of the other list), by pane.
    var asks: [String: PlaceAsk] = [:]
    struct PlaceAsk: Equatable { let y: CGFloat; let gen: Int }

    // MARK: kept, read by functions and the state row only
    @ObservationIgnored var token = 0
    @ObservationIgnored var openFrom: CGRect = .zero      // the clip's first box (global)
    @ObservationIgnored private(set) var coverFrom: CGRect = .zero     // the cover's box at its start (global): the pane, or the swipe's clip
    @ObservationIgnored var coverReady = false                     // the cover's target box is known: its closing may start
    @ObservationIgnored var coverTo: CGRect = .zero       // the line's box in the right half, or the pane's top or bottom edge
    @ObservationIgnored var reduceMotion = false
    @ObservationIgnored var boxes: [String: CGRect] = [:]      // each list's scroll view box, global, its given offset taken off
    @ObservationIgnored var lines: [String: CGRect] = [:]      // the published line's box, global, by pane
    @ObservationIgnored var rests: [String: CGFloat] = [:]     // each list's last scroll place at rest
    @ObservationIgnored var lineH: CGFloat = 0                 // a line's height, as last published
    @ObservationIgnored var askGen = 0
    @ObservationIgnored var began: CFAbsoluteTime = 0
    @ObservationIgnored var lastMs = -1
    @ObservationIgnored var from = ""                     // anchor, top, bottom
    @ObservationIgnored var placeLate = 0
    @ObservationIgnored private(set) var settles = 0

    /// The state row's fields (rows iphone-duo.panes).
    var fields: [String: Any] {
        ["line_open": act.rawValue, "line_open_ms": lastMs, "line_open_from": from, "line_open_place_late": placeLate, "line_open_settles": settles]
    }

    // MARK: where an act may run
    var m: AppModel { .shared }
    // `panes` (where an act may run): DuoPanesLineOpenPlaces.swift (DL2: moved as it is, for the room this file's line count keeps)

    /// PhoneStackPace.quietPush: on the two panes, a thread pushed over, popped from or replaced over the inbox is drawn without the system's
    /// slide (the line's own movement is the transition). `shown` is the stack's path before this pass, `new` the router's.
    func quiet(shown: [PhoneStackItem]?, new: [PhoneRoute]) -> Bool {
        guard let shown else { return false }
        let old: [PhoneRoute] = shown.compactMap { if case .route(let r, _) = $0 { return r }; return nil }
        guard panes else { return DuoLineOpenStack.quiet(old: old, new: new) }   // M2: one pane
        func overInbox(_ p: [PhoneRoute]) -> Bool { p.count >= 2 && p.last?.isThread == true && p[p.count - 2] == .inbox }
        return (overInbox(new) && (old == Array(new.dropLast()) || overInbox(old))) || (overInbox(old) && new == Array(old.dropLast()))
    }

    // MARK: the open (InboxPhoneOpenAsk's handed-on open, the open's pass)
    /// The open of a line: when the panes take it, the act starts here and `open` runs inside a transaction that carries the keys' cross-fade;
    /// else `open` runs as before.
    func opens(reduceMotion: Bool, _ open: () -> Void) {
        let left = DuoPanesActs.left(m)
        let travels = panes && left == "mailboxes", another = panes && left == "list" && PhoneRouter.shared.nav.top?.isThread == true
        guard (panes && (travels || another)) || DuoLineOpenStack.onePane else { open(); return }
        token &+= 1
        act = .open; self.reduceMotion = reduceMotion; began = CFAbsoluteTimeGetCurrent(); lastMs = -1; if DuoLineOpenStack.onePane { DuoLineOpenStack.began(reduceMotion: reduceMotion) }
        let mail = PhoneFrameState.shared.stackBox
        if travels || DuoLineOpenStack.onePane, let box = lines[travels ? "mail" : "stack"] {   // M2: the stack's lit line
            openFrom = box; from = "anchor"
        } else if another, let box = lines["list"], let list = boxes["list"] {
            // the line's box moved into the right pane: as wide as the pane less the line's own side insets
            let lead = box.minX - list.minX, trail = list.maxX - box.maxX
            openFrom = CGRect(x: mail.minX + lead, y: box.minY, width: max(0, mail.width - lead - trail), height: box.height); from = "anchor"
        } else {
            openFrom = .null; from = "none"   // no box: no clip, the content's opacity alone (the lead, 03:29)
        }
        if travels {
            compare(follower: "list", live: CGFloat(InboxPhoneScroll.scrollY))
            lifted = !reduceMotion
            withAnimation(reduceMotion ? nil : Self.listCurve(Self.openMs)) { travel = 1 }
        }
        openGen &+= 1
        var tr = Transaction()
        tr[DuoLineOpenKeysFade.self] = reduceMotion ? nil : .easeInOut(duration: Double(WhooshConstants.LINE_OPEN_KEYS_MS) / 1000).delay(Self.clipDelay)
        withTransaction(tr) { open() }
    }

    // MARK: the list's place (DuoPanesView's listOverMailboxes)
    /// The list's offset: over the right half at travel 0, in the left pane at 1; `dragX` the finger's own (the edge swipe to Mailboxes).
    func listOffset(dragX: CGFloat) -> CGSize {
        #if os(iOS)
        let place = phonePlace   // DL2 (2): the form by the lists measured, never by the sign (DuoPanesLineOpenPlaces.swift)
        #else
        let place = self.place.width > 0 ? self.place : CGSize(width: DuoPanesState.shared.list.width, height: 0)   // no right list measured: one pane over, as before
        #endif
        return CGSize(width: place.width * (1 - travel) + dragX, height: place.height * (1 - travel))
    }
    /// Mailboxes under the list: LINE_OPEN_MAILBOXES_SHIFT_PT toward the left edge while the list stands in the pane.
    var mailboxesShift: CGFloat { -Self.shift * travel }

    /// The list pane's `shows` (Mailboxes shown) changed: an act already drives the travel; the mail's close by a key starts the close here
    /// (the key's pass); any other change goes in the panes' spring, as before.
    func follow(shows: Bool, was: Bool, reduceMotion: Bool) {
        let target: CGFloat = shows ? 0 : 1
        guard was != shows else { if act == .none { travel = target }; return }   // the pane's first layout: the travel stands, no movement
        guard travel != target, act != .open, act != .swipe else { return }
        if !shows, PhoneRouter.shared.nav.top?.isThread == true { plainOpen(); return }   // a mail opened by another door
        // a person's own back swipe on the stack already took the mail away: no cover, the list only returns
        if shows, panes, PhoneRouter.shared.nav.top?.isThread != true, !DuoPanesState.shared.sideMailboxes, !PhoneStackPace.shared.fingerPop { close(reduceMotion: reduceMotion); return }
        withAnimation(DuoPanesMotion.animation(reduceMotion)) { travel = target }
    }

    /// Back by a key, on the key's pass: the list travels back now; the cover stands over the right half and closes when the line's box is
    /// known (the next pass, `lineSeen`), or into the pane's top or bottom edge.
    func close(reduceMotion: Bool) {   // M2: the stack's key Back too
        token &+= 1
        act = .close; self.reduceMotion = reduceMotion; began = CFAbsoluteTimeGetCurrent(); lastMs = -1; from = ""
        compare(follower: "mail", live: rests["list"] ?? 0)
        if reduceMotion { travel = 0; settle(token); return }   // Reduce Motion: a cut (the lead, 03:47)
        coverFrom = PhoneFrameState.shared.stackBox; coverTo = coverFrom; coverReady = false; lifted = true; coverOn = true
        withAnimation(reduceMotion ? nil : Self.listCurve(Self.closeMs)) { travel = 0 }
        wantsLine = true; lineAsk &+= 1
    }

    // MARK: the finger (DuoPanesView's backSwipe)
    /// A move of the list's edge swipe while a mail is open beside it: the list and the mail's clip follow the finger's share. True when taken.
    func swipe(_ dx: CGFloat) -> Bool {
        guard panes, PhoneRouter.shared.nav.top?.isThread == true, DuoPanesActs.left(m) == "list", place.width > 1 else { return false }
        if act != .swipe { token &+= 1; act = .swipe; reduceMotion = DuoPanesMotion.systemReducesMotion; began = CFAbsoluteTimeGetCurrent(); lastMs = -1; lifted = true; wantsLine = true; lineAsk &+= 1 }
        travel = max(0, min(1, 1 - dx / place.width))
        return true
    }

    /// The swipe's end: the mail closes (the cover from the clip's place into the line), or the list returns; either in the remaining share of
    /// LINE_CLOSE_MS.
    func swipeEnded(closes: Bool) {
        guard act == .swipe else { return }
        let rest = max(1, Int((Double(Self.closeMs) * Double(closes ? travel : 1 - travel)).rounded()))
        if closes {
            coverFrom = clipBox(travel); coverTo = lineInRight(); from = lines["list"] == nil ? edgeWord() : "anchor"
            act = .close; coverOn = true; wantsLine = false; coverReady = true
            withAnimation(reduceMotion ? nil : Self.listCurve(rest)) { travel = 0 }
            coverGen &+= 1   // the cover closes from where the clip stood
        } else {
            let t = token
            withAnimation(reduceMotion ? nil : Self.listCurve(rest)) { travel = 1 } completion: { DuoPanesLineOpen.shared.settle(t) }
        }
    }

    /// The mail's clip at a share `t` of the swipe (global): between the line (at its travelling place) and the pane.
    func clipBox(_ t: CGFloat) -> CGRect {
        let pane = PhoneFrameState.shared.stackBox, line = lineInRight()
        return CGRect(x: line.minX + (pane.minX - line.minX) * t, y: line.minY + (pane.minY - line.minY) * t,
                      width: line.width + (pane.width - line.width) * t, height: line.height + (pane.height - line.height) * t)
    }

    // MARK: the settle (the one completion, off the input path)
    func settle(_ t: Int) {
        guard t == token else { return }
        lastMs = Int(((CFAbsoluteTimeGetCurrent() - began) * 1000).rounded())
        act = .none; lifted = false; coverOn = false; wantsLine = false; coverReady = false; DuoLineOpenStack.ended()
        settles &+= 1
    }
}
