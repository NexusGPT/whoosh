import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// Round 3 (lead, int8 picture iphone-thread-reply-cancelled): when a reply card appears or changes under the open mail (draft kept, sending,
/// sent, not sent), the open mail scrolls so that card is fully in view above the foot bar. The cards are the reply part's (ReplyPhoneCards);
/// this file only watches what they draw and moves the open mail's own scroll.
@MainActor
enum ThreadCardFocus {
    /// The id of the room under the cards, and of the cards' last line (the scroll's target).
    static let anchor = "iphone-thread.cards.end"
    static let cardsEnd = "iphone-thread.cards.last"

    /// Merge 22's round: the cards ended under the foot bar (draft 807 to 951, sent 565 to 734, the bar's top at 690): the target was the room's
    /// bottom at the scroll view's bottom (840), and the foot is drawn over the page. The target is now the bar's own top: the cards' last line
    /// stands one gap above the top of the frame's foot ground (PhoneFrameState.ground, the `bar_top` this file serves), whatever the view's size.
    static let gap: CGFloat = WhooshSpacing.s8

    /// The bar's top in global points; nil while the frame draws no foot ground under this screen.
    static var barTop: CGFloat? { let g = PhoneFrameState.shared.ground; return g.height > 0 ? g.minY : nil }

    /// The room under the cards: the foot bar's height over the view plus the gap, so the content's bottom edge, scrolled to, leaves the cards'
    /// end the gap above the bar (the local7 run: the 150 fade floor and an anchor computed at call time left the sending card 206 under the bar).
    static func room(view: CGRect) -> CGFloat {
        guard view.height > 0, let line = clearLine(width: view.width) else { return gap + capsuleRoom }
        return max(gap, view.maxY - line + gap)
    }

    /// The line the cards' end must stand a gap above: the bar's top, or the undo capsule's top while it is up, whichever is higher. The
    /// capsule stands 12 above the frame's FOOT TOP (PhoneUndoHost.room, root 7e2d68481), not above the paper ground: local8 measured the
    /// ground 9.7 under the foot's top, and the sending card ended 1.7 into the capsule (cards 715.7, capsule 714).
    /// The frame is not settled under the page: the reply's cover is opening or closing (root's PhoneStackCover), or the keyboard is still up
    /// (a send gives it back, letGoOfKeys): the frame draws no foot meanwhile, so the card's one scroll waits (local20: the sending card's
    /// scroll ran with no bar and no capsule counted, its end at the view's bottom less the gap, 832).
    @MainActor static var coverMoves: Bool {
        let f = PhoneFrameState.shared
        return f.coverClosing || f.coverMoving || f.keyboardHeight > 0
    }

    /// The last bar top and foot top drawn, with the view's width they were drawn at: while the frame draws no foot for a moment (the reply's
    /// cover, the keyboard going down after a send), the room keeps them, so the card's one scroll lands above the bar and the capsule
    /// (local29: the sending card at 831.9, the view's bottom less the gap, under the bar 772 and the capsule 714).
    private static var kept: (width: CGFloat, bar: CGFloat?, foot: CGFloat?) = (0, nil, nil)

    @MainActor static func clearLine(width w: CGFloat) -> CGFloat? {
        if kept.width != w { kept = (w, nil, nil) }
        if let b = barTop { kept.bar = b }
        let footBox = PhoneFrameState.shared.footTop
        if footBox.height > 0 { kept.foot = footBox.minY }
        let capsule: CGFloat? = capsuleRoom > 0 ? kept.foot.map { $0 - capsuleRoom } : nil
        switch (kept.bar, capsule) {
        case let (b?, c?): return min(b, c)
        case let (b?, nil): return b
        case let (nil, c?): return c
        default: return nil
        }
    }

    /// While the frame's undo capsule stands above the bar (PhoneUndoHost: 12 above the foot, PhoneMetrics.undoHeight tall: "Sending to … ·
    /// Undo"), the room holds it too, so the card's last line stands clear above it (pair 081 of 8359395b7: the capsule lay over the sending
    /// card's "Undo send … to Linea Supply" line). The capsule's state is the registered source's, the same test the host draws by.
    @MainActor static var capsuleRoom: CGFloat {
        let up = PhoneRegistry.undoSource.map { $0.undoNote != nil || $0.undoFailure != nil || $0.undoDone != nil } ?? false
        return up ? WhooshSpacing.s12 + PhoneMetrics.undoHeight : 0
    }

    /// The kind of each card under the mail, oldest first: each send's state, then "draft" for the kept draft's card.
    static func kinds(threadId: String, m: AppModel) -> [String] {
        let q = QuickReplyModel.shared
        _ = (q.draftsRevision, q.phase, q.lastDeletedDraft)   // observed, as ReplyPhoneCards observes them
        var k = ThreadCards.outgoing(threadId: threadId, core: m.core).map { word($0.state) }
        if ThreadCardsRegistry.cardDraft(q.drafts.drafts(threadId: threadId, core: m.core), q) != nil { k.append("draft") }
        return k
    }

    static func word(_ s: ThreadCards.OutState) -> String {
        switch s {
        case .waiting: "waiting"          // the undo window (int14b: kept apart from sending, so a late card can be told from an early read)
        case .sending: "sending"
        case .offline: "offline"
        case .sent: "sent"
        case .failed: "failed"
        }
    }

    /// `iphone-thread.cards`: the cards' kinds, where they are and where the open mail's visible area is, in global points.
    static func row(_ m: AppModel) -> [ControlRow] {
        guard let t = ThreadPhoneState.shared.thread(m) else { return [] }
        let f = ThreadCardFrames.shared
        return [["ax": "iphone-thread.cards", "kinds": kinds(threadId: t.threadId, m: m), "cards_top": Double(f.cards.minY),
                 "cards_bottom": Double(f.cards.maxY), "view_top": Double(f.view.minY), "view_bottom": Double(f.view.maxY),
                 "bar_top": Double(PhoneFrameState.shared.ground.minY), "scrolls": f.scrolls,
                 "content_w": Double(f.content.width), "view_w": Double(f.view.width),
                 "reveal_animated": f.lastReveal.animated, "reveal_in_cut": f.lastReveal.cut,
                 // round 5: the reveal's own state, so a reader waits for the motion to end (late) before it judges the card (wrong)
                 "pending": f.pending, "revealing": f.revealing, "cover_moves": coverMoves,
                 // r5 (6560c668f: the draft read the 0-high 636.79 frame, pending False): who wrote the record, and what the seen record holds
                 "cards_page": f.cardsPage, "cards_thread": f.cardsThread, "cards_dropped": f.dropped,
                 "seen_thread": f.seenThread ?? "", "seen_kinds": f.seenKinds, "dropped_page": f.droppedPage,
                 "dropped_view": f.droppedView.isNull ? [] : [Double(f.droppedView.minX), Double(f.droppedView.minY), Double(f.droppedView.width), Double(f.droppedView.height)]]]
    }
}

/// Where the cards and the open mail's scroll view are, in global points, written by their views, read by the socket only.
@MainActor
final class ThreadCardFrames {
    static let shared = ThreadCardFrames()
    var cards: CGRect = .zero
    var view: CGRect = .zero
    /// The open mail's whole content: never wider than the scroll view (int12, the widened page).
    var content: CGRect = .zero
    /// How many times a card's change scrolled the open mail.
    var scrolls = 0
    /// The last card scroll: animated or not, and made inside the send's cut (served `reveal_animated`, `reveal_in_cut`).
    var lastReveal: (animated: Bool, cut: Bool) = (false, false)
    /// The open mail's cards as last seen, kept outside the view: a change made while the reply screen covers the mail (the view under it is
    /// not updated) still counts when the mail shows again (int10b: the draft, sending and not-sent cards did not scroll).
    private(set) var seenThread: String?
    private(set) var seenKinds: [String] = []
    private init() {}
    /// r5, served only: the page and thread whose cards wrote `cards` last; the card reports dropped by a page not counted as shown, and
    /// the last dropping page's number and box (round 2: why page 249 did not count as shown is not served otherwise).
    private(set) var cardsPage = 0, cardsThread = "", dropped = 0, droppedPage = 0, droppedView: CGRect = .null
    /// True when the page is the stack's top whose box test fails (round 4) and the report asks the card's scroll: the slot then calls it.
    func note(_ page: ThreadPageBox?, _ thread: String, _ box: CGRect) -> Bool {
        page?.cards = box          // the page keeps its cards' box, taken or not (takeBack)
        if page.shown { cardsPage = page?.serial ?? 0; cardsThread = thread; return false }
        guard let p = page, p.takesCards else { dropped += 1; droppedPage = page?.serial ?? 0; droppedView = page?.view ?? .null; return false }
        cardsPage = p.serial; cardsThread = thread
        return setCards(box) || revealed
    }
    /// The page on screen takes its own cards' last box back (its reports were dropped while its box did not count as shown), in the pass
    /// where the cover ends (ThreadPhoneScreen.revealCards).
    func takeBack(_ page: ThreadPageBox) {
        guard page.takesCards, !page.cards.isNull, page.cards != cards else { return }
        cards = page.cards; cardsPage = page.serial
    }

    /// True when `kinds` differ from what this open mail last saw and a card is there. The FIRST sight of each open records without a scroll
    /// (every open forgets the record, ThreadPhoneState.reset): a mail that opens shows its top. A later sight within the same open (the mail
    /// showing again after the reply covered it) scrolls a card that came into being or changed state meanwhile: a send just made, or its
    /// refusal, is never left under the fold (the lead's rule, 20 Nov; bf3a0b787 made every appear record only, and the refused card of the
    /// pictures reply-not-sent, -details, -retry stayed out of sight on 98df41cfb).
    func takes(_ kinds: [String], thread: String) -> Bool {
        defer { seenThread = thread; seenKinds = kinds }
        guard seenThread == thread else { return false }
        let changed = kinds != seenKinds && !kinds.isEmpty
        if changed { pending = true }
        return changed
    }

    /// A card came into being or changed and is waiting for its ONE scroll (the screen's revealCards clears it when it scrolls).
    var pending = false
    /// A card's one scroll put the page at its end, and neither the reader's scroll nor a row's tap has moved it since (followGrowth).
    var revealed = false
    /// The card's animated scroll is running (its completion clears it): the newest card's keeping waits for it.
    var revealing = false

    /// The cards' frame from their view; true while a scroll waits and the card has its size (the screen then scrolls once).
    func setCards(_ frame: CGRect) -> Bool {
        defer { cards = frame }
        return pending && frame.height > 0
    }

    /// The mail closed or changed: the next sight is a first sight.
    func forget() { seenThread = nil; seenKinds = []; pending = false; revealed = false; revealing = false }
}

/// The cards' place under the open message: the reply part's cards, read again every tick while a send waits (the outbox stream sends no
/// tick when a send turns refused, ReplyPhoneCards.swift:22), and `changed` called when the kinds differ from the last ones seen, on a change
/// or when the mail shows again.
struct ThreadCardsSlot: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let changed: () -> Void

    var body: some View {
        let m = AppModel.shared
        let pending = ThreadCardFocus.kinds(threadId: thread.threadId, m: m).contains { $0 == "waiting" || $0 == "sending" }
        TimelineView(.animation(minimumInterval: 0.25, paused: !pending)) { _ in
            let kinds = ThreadCardFocus.kinds(threadId: thread.threadId, m: m)
            ReplyPhoneCards(threadId: thread.threadId, messageId: thread.messageId)
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if ThreadCardFrames.shared.note(page, thread.threadId, $0) { changed() }; guard page.shown else { return }; if ThreadCardFrames.shared.setCards($0) || ThreadCardFrames.shared.revealed { changed() } }
                .onAppear {
                    if Self.sending(kinds) { Self.letGoOfKeys() }
                    // the first sight of an open records; the mail showing again within the open scrolls a card that changed meanwhile
                    if ThreadCardFrames.shared.takes(kinds, thread: thread.threadId) { changed() }
                }
                .onChange(of: kinds) { old, new in
                    // a send gives the keyboard back. Not the draft card: letting go there (d402eb5c1) left the draft and sent cards unscrolled
                    // in the local build's run (scrolls equal to the mark in both), so it is taken back.
                    if Self.sending(new) && !Self.sending(old) { Self.letGoOfKeys() }
                    if ThreadCardFrames.shared.takes(new, thread: thread.threadId) { changed() }
                }
        }
    }

    private static func sending(_ kinds: [String]) -> Bool { kinds.contains { $0 == "waiting" || $0 == "sending" } }

    /// A send gives the keyboard back in the same turn, as the Mac's quick reply does (QuickReplyModel.swift:216-226 `letGoOfKeys`). Fourth
    /// phone run: the keyboard stayed up over the open mail after the send (`bar_top` 396 of 840), and the waiting card stood under the bar.
    /// No field of the open mail itself holds it; the first responder anywhere is asked to resign.
    private static func letGoOfKeys() {
        #if canImport(UIKit)
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        #endif
    }
}
