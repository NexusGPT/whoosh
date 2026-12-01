import SwiftUI

/// Unit M1 (DuoPanesLineOpen.swift): the boxes and the places the two lists report, the published line, and where a closing line stands.
extension DuoPanesLineOpen {
    /// An open with no pending line (a key, a search result, a notice, a reply's return; the lead, 03:29): no clip and no wash it has no box
    /// for, the content's opacity alone; the list travels only when it changes halves. Called by the list pane's follow and the mail page.
    func plainOpen() {
        guard panes || DuoLineOpenStack.onePane, act == .none else { return }
        let reduceMotion = DuoPanesMotion.systemReducesMotion
        token &+= 1; act = DuoLineOpenStack.onePane ? .fade : .open; if DuoLineOpenStack.onePane { DuoLineOpenStack.began(reduceMotion: reduceMotion) }; self.reduceMotion = reduceMotion; began = CFAbsoluteTimeGetCurrent(); lastMs = -1
        openFrom = .null; from = "none"
        if DuoPanesActs.left(m) == "list", travel < 1 {
            lifted = !reduceMotion
            withAnimation(reduceMotion ? nil : Self.listCurve(Self.openMs)) { travel = 1 }
        }
        openGen &+= 1
    }

    /// The two panes drawn with the list shown, no search: the line's movement owns a thread's push and pop over the inbox there.
    var panes: Bool {
        let p = DuoPanesState.shared
        return p.drawn && !p.listHidden && DuoPanesActs.arrangementNow() == PhoneArrangementRule.twoPanes && !SearchPhoneModel.shared.active
    }

    // MARK: the list's place on the phone (DL2 commit 2; the Mac's lines stand as they were in DuoPanesLineOpen.swift)
    #if os(iOS)
    /// DL2 (2): the place for the list's offset (the pane's own points), else one pane over (the list pane's own width), by whether BOTH lists
    /// were measured (their boxes kept), never by the sign of the place just written (DL1: the two forms could take turns).
    var phonePlace: CGSize {
        let measured = boxes["mail"] != nil && boxes["list"] != nil
        return measured ? place : CGSize(width: DuoPanesState.shared.list.width, height: 0)
    }
    /// The offset at the travel, in the pane's own points, the finger's left out: what listBox takes off (times the scale, `boxScale`).
    var placedOffset: CGSize { CGSize(width: phonePlace.width * (1 - travel), height: phonePlace.height * (1 - travel)) }
    /// DL2 (1): the frame's scale (PhoneFrame.swift: `.scaleEffect(scale)`, a test space; 1 on a device): an offset of o in the pane's points
    /// moves the list's box by o x scale in the boxes' global points.
    static var boxScale: CGFloat { PhoneFrameState.shared.scale > 0 ? PhoneFrameState.shared.scale : 1 }
    /// DL2 (3): a place written only when it moves by half a point or more (FootFacts' half point grid, PhoneOwnFoot.swift).
    static func moved(_ p: CGSize, from q: CGSize) -> Bool { abs(p.width - q.width) >= 0.5 || abs(p.height - q.height) >= 0.5 }
    #endif

    // MARK: the boxes and places the lists report (InboxPhoneScreen, InboxPhoneCurrentRow)
    /// A list's scroll view box (global, at layout). The list pane's own list stands offset: the offset it was given is taken off.
    func listBox(_ box: CGRect, pane: String?) {
        guard let pane, act == .none else { return }
        let first = boxes[pane] == nil
        #if os(iOS)
        let s = Self.boxScale, off = pane == "list" ? placedOffset : .zero   // DL2 (1): the offset taken off in the box's own (global) points
        boxes[pane] = box.offsetBy(dx: -off.width * s, dy: -off.height * s)
        #else
        let off = pane == "list" ? listOffset(dragX: 0) : .zero
        boxes[pane] = box.offsetBy(dx: -off.width, dy: -off.height)
        #endif
        if let r = boxes["mail"], let l = boxes["list"] {
            let p = CGSize(width: r.minX - l.minX, height: r.minY - l.minY)
            #if os(iOS)
            // DL2 (1): the place in the pane's own points (the global distance over the scale); (3): half a point or more, and through the
            // frame's door under its own name (a runaway trips and is served, frame_loop_trips)
            let q = CGSize(width: p.width / s, height: p.height / s)
            if Self.moved(q, from: place), PhoneFrameLoop.pass("duo-place", Double(q.width), Double(q.height), 0, 0) {
                DuoPlaceWatch.wrote(q, old: place, list: l, mail: r, form: boxes["mail"] != nil && boxes["list"] != nil ? "place" : "pane", travel: travel)   // DL2: test copies only
                place = q
            }
            #else
            if p != place { place = p }
            #endif
        }
        if first, pane == "list", let y = rests["mail"] { ask("list", y) }   // the pane's first layout takes the right list's place
    }

    /// A list's scroll came to rest: the other list takes its place (Mailboxes at the left: the hidden left list follows the right one; a mail
    /// open: the stack's covered list follows the left one).
    func rested(_ pane: String?, y: CGFloat) {
        guard let pane, panes else { return }
        rests[pane] = y
        let leader = DuoPanesActs.left(m) == "mailboxes" ? "mail" : "list"
        if pane == leader { ask(leader == "mail" ? "list" : "mail", y) }
    }

    func ask(for pane: String?) -> PlaceAsk? { pane.flatMap { asks[$0] } }

    func ask(_ pane: String, _ y: CGFloat) {
        guard asks[pane]?.y != y else { return }
        rests[pane] = y; askGen &+= 1; asks[pane] = PlaceAsk(y: y, gen: askGen)
    }

    /// The open's and the Back's pass: the follower's place against the leader's; a difference is set without animation and counted.
    func compare(follower: String, live: CGFloat) {
        if abs((rests[follower] ?? live) - live) >= 0.5 { placeLate &+= 1; ask(follower, live) }
    }

    /// The line a row publishes: the one being opened (S8's pending), or the open mail's current line while a close or a swipe asks it.
    static func publishes(_ r: InboxRow, beside: Bool, current: Bool) -> Bool {
        guard beside || DuoLineOpenStack.onePane else { return false }
        if InboxPhoneOpenAsk.shared.pending == r.messageId { return true }
        if r.messageId == DuoLineOpenStack.closingId, shared.wantsLine { return true }   // M2: the closing mail's line on the stack
        return current && shared.wantsLine
    }

    /// A published line's box (global), or its absence once asked: the open keeps it; the close's cover closes into it now.
    func lineSeen(_ box: CGRect?, pane: String?) {
        let pane = pane ?? "stack"   // M2: the stack's list reports no pane
        if let box { lines[pane] = box; lineH = box.height } else { lines[pane] = nil }
        guard pane == "list" || pane == "stack", wantsLine, act == .close || act == .swipe else { return }
        if act == .close {
            wantsLine = false
            coverTo = lineInRight(); from = box == nil ? edgeWord() : "anchor"; coverReady = true
            coverGen &+= 1
        }
    }

    /// The left list's current line moved to where the list stands in the right half; with no line published, the pane's top or bottom edge by
    /// the line's index against the left list's scroll place (in published lines' heights).
    func lineInRight() -> CGRect {
        let pane = PhoneFrameState.shared.stackBox
        if DuoLineOpenStack.onePane, let b = lines["stack"] { return b }
        if let b = lines["list"] { return b.offsetBy(dx: place.width, dy: place.height) }
        return edgeWord() == "top" ? CGRect(x: pane.minX, y: pane.minY, width: pane.width, height: 0)
                                   : CGRect(x: pane.minX, y: pane.maxY, width: pane.width, height: 0)
    }

    func edgeWord() -> String {
        let rows = InboxPhoneState.shared.rows(m), id = ThreadPhoneState.shared.target(m)
        let i = rows.firstIndex { $0.messageId == id } ?? 0
        let y = DuoLineOpenStack.onePane ? CGFloat(InboxPhoneScroll.scrollY) : rests["list"] ?? 0   // M2: the stack's own list
        let top = lineH > 0 ? Int(y / lineH) : 0
        return i < top ? "top" : "bottom"
    }

}
