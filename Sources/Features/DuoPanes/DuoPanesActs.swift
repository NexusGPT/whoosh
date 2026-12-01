import SwiftUI

/// What the two panes do on their own (M1, "Open to read, close to keep your place": opening the phone on a mail puts the list beside it with
/// that mail selected). The right pane is the phone's one stack; at rest it would draw the inbox a second time beside the list, so it holds a
/// mail: the one it held last, else the list's focused row, else the first. Nothing is opened while the search, a sheet or another screen is up.
@MainActor
enum DuoPanesActs {
    static let inboxSurface = "iphone-inbox"
    static let replyOverlay = "iphone-reply"

    /// The column's Hide list key (DuoPanesHook.hideList, the duo-column part's seam): hides the list pane, or shows it again. True when hidden.
    @discardableResult
    static func toggleList() -> Bool {
        let panes = DuoPanesState.shared
        // the root lays the side pane at its new size (0 or the list's half) in the frame's spring, nil under Reduce Motion
        let reduceMotion = DuoPanesMotion.systemReducesMotion
        withAnimation(DuoPanesMotion.animation(reduceMotion)) { panes.listHidden.toggle(); panes.sideMailboxes = false }; DuoPaneDrag.shared.keyed(hidden: panes.listHidden)   // D1a: Hide list is the rest "full"
        return panes.listHidden
    }

    /// The left pane shows the mail while the reply is written on the right (O2, M3: "the mail stays whole on the left while you write"), and
    /// while a new message started from that mail stands right (unit D3, F2: after the reply's "Attach a file" the list took the left half).
    /// ONE RULE, the levels' (PhonePanes.levelAbove): the level above the right half's screen is the mail.
    static func leftHoldsTheMail(_ m: AppModel) -> Bool { PhonePanes.levelAbove(rightSurface(m)) == ThreadPhoneState.overlayId }

    /// What the left pane holds: the mail (O2), the search's results (O3), Mailboxes (the level above the list on the right, ruling D2, or the
    /// back from the list), else the list (O1).
    static func left(_ m: AppModel) -> String {
        if leftHoldsTheMail(m) { return "mail" }; if let w = DuoPanesOpener.word(m) { return w }
        // RULING D2-S (24 Nov): the results on the right (the search opened from the list, no mail open) have the list they started from left
        if SearchPhoneModel.shared.active { return resultsRight(m) ? "list" : "search" }
        return DuoPanesState.shared.sideMailboxes || mailboxesAbove(m) ? "mailboxes" : "list"
    }

    /// RULING D2-S (the lead, 24 Nov; the owner): the search opened
    /// from the list with NO mail open keeps the right half for its results, the stack's inbox drawn as the search (PhonePanes.levelAbove:
    /// the search's level above is its list). A found mail tapped there is pushed over it: the mail right, the results left (O3), and Back
    /// gives the results the right half again. The search opened while a mail stands right (O3, `openSearchKeepingThread`) is unchanged: the
    /// search left, the mail right. True on the two panes, the list shown, the search up and the stack's top the inbox.
    static func resultsRight(_ m: AppModel) -> Bool {
        let panes = DuoPanesState.shared, nav = PhoneRouter.shared.nav
        return panes.drawn && !panes.listHidden && SearchPhoneModel.shared.active && nav.searching && nav.top == .inbox && !leftHoldsTheMail(m)
            && PhonePanes.levelAbove("iphone-search") == InboxPhoneActs.surface   // the one rule's row
    }

    /// The half that draws the search in place (PhonePanes.searchHalf): the right ("mail") while the results hold it, else the list's half
    /// on the two panes; nil off the two panes or with the list hidden (one pane: the stack's).
    static func searchHalf(_ m: AppModel) -> String? {
        let panes = DuoPanesState.shared
        guard panes.drawn, !panes.listHidden, arrangementNow() == PhoneArrangementRule.twoPanes else { return nil }
        return resultsRight(m) ? "mail" : "list"
    }

    /// The screen the closed Duo shows, which the right half keeps (ruling D2): the reply when it is up, else the stack's top page (the router's
    /// path less a cover; Mailboxes, the stack's root, with an empty path).
    static func rightSurface(_ m: AppModel) -> String {
        if m.overlay == replyOverlay { return replyOverlay }   // the reply is a cover, never on the stack (leftHoldsTheMail reads this)
        return PhoneCover.stacked(PhoneRouter.shared.nav.path).last?.surfaceName ?? MailboxesKeys.surface
    }

    /// RULING D2, ROW 1: the right half shows a message list (the closed Duo was on the list), so the left half shows the level above it,
    /// Mailboxes (PhonePanes.levelAbove, the one rule). Not while the search is up (O3 as built).
    static func mailboxesAbove(_ m: AppModel) -> Bool {
        !SearchPhoneModel.shared.active && PhonePanes.levelAbove(rightSurface(m)) == MailboxesKeys.surface
    }

    /// PhonePanes.sideMailboxes (the frame's seam, the router calls it): true shows Mailboxes in the list pane, false the list again. True when
    /// the pane took it: for `show`, two panes drawn, the list not hidden, the pane holding neither the mail nor the search; for the list
    /// again, when the pane showed Mailboxes. The change runs in the panes' spring (nil when the system reduces motion).
    @discardableResult
    static func sideMailboxes(_ show: Bool) -> Bool {
        let panes = DuoPanesState.shared, m = AppModel.shared
        if show {
            // D2: with the list on the right, Mailboxes already stands left as its level above: the way up is the stack's own (Mailboxes on the
            // right), never a second Mailboxes in the left half (a key that would do nothing)
            let why = !panes.drawn ? "not drawn" : (panes.listHidden ? "list hidden" : (leftHoldsTheMail(m) ? "holds the mail" : (SearchPhoneModel.shared.active ? "search" : (mailboxesAbove(m) ? "level above" : ""))))
            panes.sideAnswer = "show: " + (why.isEmpty ? "taken" : why)
            guard why.isEmpty else { return false }
        } else {
            panes.sideAnswer = "list: " + (panes.sideMailboxes ? "taken" : "not shown")
            guard panes.sideMailboxes else { return false }
        }
        let reduceMotion = DuoPanesMotion.systemReducesMotion
        withAnimation(DuoPanesMotion.animation(reduceMotion)) { panes.sideMailboxes = show }
        return true
    }

    /// PhonePanes.sideSurface: the list pane's screen word while it shows Mailboxes, else nil.
    static func sideSurface() -> String? { left(AppModel.shared) == "mailboxes" ? MailboxesKeys.surface : nil }

    /// The list pane's own foot (O1 `listBar`): the inbox's keys, the search's while it is open, Mailboxes' while the pane shows it; none while
    /// the pane holds the mail (O2).
    static func listFoot(_ m: AppModel) -> String? {
        if leftHoldsTheMail(m) || DuoPanesOpener.holds(m) { return nil }
        // D2-S: the search's ONE field stands with the results: none in this half while the results hold the right half (the frame's foot)
        if SearchPhoneModel.shared.active { return resultsRight(m) ? nil : "iphone-search" }
        return left(m) == "mailboxes" ? MailboxesKeys.surface : InboxPhoneActs.surface
    }

    /// Called when the panes appear and whenever the screen on top or the search's first result changes.
    static func keepAMailOpen(_ m: AppModel) {
        let panes = DuoPanesState.shared
        panes.note("DuoPanesActs.keepAMailOpen")
        guard panes.drawn else { return }
        // THE LIST HIDDEN (the lead's ruling, 23 Nov, way 5): one pane only, the search opens in the stack exactly as on the closed screen:
        // no preview and no held mail over it (they covered the search at once); Cancel returns to the mail (the inbox again, M1 below)
        // D2-S: the live preview (O3, M4) only for the search opened over a mail (the router's kept shape); the results on the right open none
        if SearchPhoneModel.shared.active { if !panes.listHidden, PhoneRouter.shared.nav.keptBySearch { preview(m) }; return }
        panes.previewing = nil
        panes.heldFor = nil
        panes.handed = nil
        if m.overlay == ThreadPhoneState.overlayId {
            if replaceAGoneMail(m) { return }   // R8: a mail the list shown no longer holds never stays as "not here" beside it
            panes.kept = ThreadPhoneState.shared.target(m)
            return
        }
        // RULING D2 (24 Nov) REPLACES M1's opening of a mail beside the list: the closed Duo on the list opens on the list in the right half,
        // Mailboxes in the left (PhonePanes.levelAbove); no mail is opened for it. With the list HIDDEN there is one pane and no level beside
        // it: the way 5 rule stays (the lead, 23 Nov: Cancel of the search returns to the mail held before)
        guard panes.listHidden, m.overlay == nil, onTheInbox(m) else { return }
        let rows = InboxPhoneState.shared.rows(m)
        guard !rows.isEmpty else { return }
        let want = panes.kept ?? m.focusedMessageId
        let index = want.flatMap { id in rows.firstIndex { $0.messageId == id } } ?? 0
        _ = PhoneRouter.shared.openThread(row: index)
    }

    /// O3, M4 ("Search with a live preview"): while the search is up, the right pane shows the first result's mail, its found passage
    /// unfolded as the search's own open does (ThreadPhoneState.open(messageId:unfolding:)), and follows the first result as the words change.
    /// A result the person opened stays: the preview no longer follows once the mail on the right is not the one it opened. Nothing is written
    /// to the recent searches (only the search's own open and its submit write them).
    static func preview(_ m: AppModel) {
        let panes = DuoPanesState.shared, thread = ThreadPhoneState.shared
        panes.note("DuoPanesActs.preview")
        guard let first = SearchPhoneModel.shared.results.first else { holdTheMail(m); return }
        // a mail the person opened (any mail other than the one the preview opened, whatever the screen on top says at that instant): the preview
        // stops for these words and never takes it back (16:2x: the second result opened, then the first came back as the preview)
        if let p = panes.previewing, let t = thread.target(m), t != p {
            panes.previewing = nil; panes.heldFor = first.row.messageId
            panes.beforeSearch = t   // the mail the person opened becomes the kept one: no result later brings it back, not the earlier one
            return
        }
        if panes.heldFor == first.row.messageId { return }
        panes.heldFor = nil
        if m.overlay == ThreadPhoneState.overlayId, thread.target(m) != panes.previewing { panes.previewing = nil; return }
        // D7 (drawing O3: the found words marked in the mail on the right): the result's passage, the Mac's own hand-over (ReaderPassage.of,
        // lane/openmail, ThreadPhoneState.open(messageId:unfolding:passage:in:)). The first result ALREADY ON THE RIGHT (the lead's device run of
        // 23 Nov, build b10b01bfc: a second search, the same first mail, found_marks 0) still takes ITS passage: skipped only when that mail
        // already holds this very passage (the same door; the open mail's builder makes the same mail's open change only its marks). A mail the
        // thread state merely remembers, with the search on top, is no preview (the 15:3x run).
        // the SEARCH's hand-over (the lead, 23 Nov: a quoted "0.84 EUR" marked its row and handed no passage): the Mac's passage when it
        // gives one, else the row's own marked line (lane/search 659513ca5), with the search's own terms (SearchPhoneModel.handOverTerms,
        // lane/search 11795a555), so the preview and a tapped result hand the same passage
        let passage = SearchPhoneFound.handOver(first, terms: SearchPhoneModel.shared.handOverTerms)
        if m.overlay == ThreadPhoneState.overlayId, thread.target(m) == first.row.messageId,
           let h = panes.handed, h.messageId == first.row.messageId, h.passage == passage { return }
        guard m.overlay == nil || m.overlay == ThreadPhoneState.overlayId else { return }
        if thread.open(messageId: first.row.messageId, unfolding: SearchPhoneModel.holder(of: first), passage: passage, in: m) {
            panes.previewing = first.row.messageId
            panes.handed = (first.row.messageId, passage)
        }
    }

    /// The search began or ended on the two panes (DuoPanesFollow): at its start the mail on the right is recorded (the kept one, from where
    /// the person left it); at its end the record goes.
    static func searchChanged(_ m: AppModel, active: Bool) {
        let panes = DuoPanesState.shared
        guard active else { panes.beforeSearch = nil; return }
        let shown = m.overlay == ThreadPhoneState.overlayId ? ThreadPhoneState.shared.target(m) : nil
        panes.beforeSearch = shown ?? panes.kept
    }

    /// THE SELECTED RESULT (drawing O3: the result whose mail the right half shows is the selected row on the left, the blue row; the lead's
    /// D6 and its ruling of 23 Nov): while the search is up on the two panes, the mail on the right when it IS one of the results (the
    /// preview's first, a tapped one); nil for the earlier mail held while there is no result, and when the search ends. The search's part
    /// READS it to draw its selected row (lane/search c70e59534; the lead's final ruling of 23 Nov: one direction); served as `search_selected`.
    static func searchSelected(_ m: AppModel) -> String? {
        guard DuoPanesState.shared.drawn, !DuoPanesState.shared.listHidden, SearchPhoneModel.shared.active, m.overlay == ThreadPhoneState.overlayId,
              let shown = ThreadPhoneState.shared.target(m) else { return nil }
        return SearchPhoneModel.shared.results.contains { $0.row.messageId == shown } ? shown : nil
    }

    /// THE LIST WITH NO ROW (the lead's ruling, 23 Nov, by the Mac's precedent: the opened Duo is "like the Mac's main window", whose reader
    /// with no mail draws its empty state, ReaderEmpty): nothing on top of the inbox, no search, no Mailboxes, the list shown and holding no
    /// row. Then the stack's half would draw the inbox's empty state a second time; the side pane's overlay draws the reader's empty state
    /// over that half instead (DuoPanesEmptyReader).
    /// R1b (the lead, 24 Nov; device s45, picture 03: the first account added, the lines arrived, no mail open, two whole inboxes side by side):
    /// the right half is empty whenever no conversation stands in it, WHETHER THE LIST HOLDS LINES OR NOT; it never draws the inbox a second
    /// time. Lines in the list: the rule M1 (keepAMailOpen, run when lines arrive) opens one at once, and the empty reader stands until it does.
    static func rightIsEmpty(_ m: AppModel) -> Bool {
        let panes = DuoPanesState.shared
        guard arrangementNow() == PhoneArrangementRule.twoPanes, !panes.listHidden, !panes.sideMailboxes, !SearchPhoneModel.shared.active else { return false }
        // RULING D2 (24 Nov): the right half keeps the closed screen, the list (its own empty state with no line), beside Mailboxes: never empty
        return m.overlay == nil && onTheInbox(m) && PhonePanes.levelAbove(InboxPhoneActs.surface) == nil
    }

    /// The arrangement THIS PASS draws (round 6, device run on 6560c668f by the hinge: at once after `fixture reset` under the half fold the
    /// served listing read `two-panes` with the reader 'iphone-inbox' and the inbox's Select and Filter twice). The frame and the root choose
    /// the arrangement in their body from the space (PhoneArrangementRule.drawn); `panes.drawn` and the stored context are written after that
    /// pass (DuoPanesWatch's next turn, the side pane's onAppear, the frame's report), so in the pass where the half fold gave way to the two
    /// panes the frame drew its column of the inbox's keys beside the list. The same rule on the space, read here, is the pass's own word.
    static func arrangementNow() -> String { PhoneArrangementRule.drawn(for: PhoneFrameState.shared.context.space) }

    /// The inbox is the screen under the reader's half: `AppModel.surface` says so, OR the router's top does (round 5, device run on b7f68be4f:
    /// right after `fixture reset` the reset writes `surface` "mac-main" before the router writes it back, PhoneRouter.swift's reset observer,
    /// and in that turn the frame drew the inbox's column beside the stack's inbox: Select and Filter twice). The frame's keys follow the
    /// router's top (PhoneFrameKeys.topSurface), so the empty reader follows it too, in the same pass.
    static func onTheInbox(_ m: AppModel) -> Bool { m.surface == inboxSurface || PhoneFrameKeys.topSurface == inboxSurface }

    /// The rule M1 is wanted: the reader's half is empty and the list holds lines (round 5: after a reset with nothing open, or a launch whose
    /// screen settled on the inbox, nothing M1 follows had moved and the empty reader stood beside 30 lines). Its change is M1's event.
    /// Round 7 (device 23c4ecfa3: after a reset under the half fold no mail opened, the empty reader stood 3 s): the event also holds M1's own
    /// first guard, `panes.drawn` (keepAMailOpen), so it turns true when M1 can act, not in the reset's pass where `drawn` is still false.
    static func wantsAMail(_ m: AppModel) -> Bool { DuoPanesState.shared.drawn && rightIsEmpty(m) && !InboxPhoneState.shared.rows(m).isEmpty }

    /// THE READER'S HALF EMPTY in either opened form (the lead's R1, 24 Nov): the two panes' right half (rightIsEmpty) or the upright split's
    /// mail half (DuoUprightSide.readerEmpty). The frame's hook (PhonePanes.readerEmpty) reads it: no foot and no column beside an empty reader.
    static func readerEmpty(_ m: AppModel) -> Bool { rightIsEmpty(m) || DuoUprightSide.readerEmpty(m) }

    /// R8 (the lead, 24 Nov; device s48 on ae66b5866: the tab changed under an open mail and the right half drew ThreadPhone's "This message
    /// is not here" beside a list of 30 lines, and beside an empty one): the open mail is GONE when the stack shows it, no search is up, and the
    /// app knows no row for it any more (AppModel.knownRow, the one ReaderThread.make reads: ThreadPhoneScreen draws `unavailable` exactly then).
    static func mailGone(_ m: AppModel) -> Bool {
        #if os(iOS)
        guard PhoneListFacts.shared.rowsKnown else { return false }   // unit A2r2.1: never judged gone beside a list that has not answered (a new scope's rows land later)
        #endif
        guard m.overlay == ThreadPhoneState.overlayId, !SearchPhoneModel.shared.active, PhoneRouter.shared.nav.sheet == nil,
              let id = ThreadPhoneState.shared.target(m) else { return false }
        return m.knownRow(id) == nil
    }

    /// R8 on the two panes and the upright split: the list holds lines, the rule M1 opens its first; no line, the mail goes and the empty reader
    /// stands (R1b). True when it acted. "Go back to the list" stays the closed screen's alone (the stack: no list beside it).
    @discardableResult
    static func replaceAGoneMail(_ m: AppModel) -> Bool {
        guard mailGone(m) else { return false }
        DuoPanesState.shared.note("DuoPanesActs.replaceAGoneMail")
        if InboxPhoneState.shared.rows(m).isEmpty { dropTheMail() } else { DuoPanesState.shared.kept = nil; _ = PhoneRouter.shared.openThread(row: 0) }
        return true
    }

    /// R5 (the lead, 24 Nov; the hidden Duo of build 0750e4ee6: `fixture accounts none` left the mail, its keys and its reply field on the
    /// right): the stack shows a mail while the engine lists no account (the last one removed), so no row of the list can be opened again.
    static func mailWithNoAccount(_ m: AppModel) -> Bool {
        #if os(iOS)
        guard PhoneListFacts.shared.rowsKnown else { return false }   // unit A2r2.3: the accounts are not read before the first landing; no account is not known yet
        #endif
        guard m.accountList.isEmpty, case .thread? = PhoneRouter.shared.nav.top else { return false }
        return true
    }

    /// R5: the mail goes, through the router's own door to the inbox (the stack's path to the inbox alone, the thread's leave run, the overlay
    /// and the surface written by the router), so the reader's half turns to its empty state and the frame's keys follow the stack's top.
    static func dropTheMail() {
        DuoPanesState.shared.note("DuoPanesActs.dropTheMail")
        DuoPanesState.shared.kept = nil
        PhoneRouter.shared.showInbox()
    }

    /// THE SEARCH IS DRAWN ONCE, ON THE LEFT (the owner's picture of 23 Nov, 09:09, the search drawn in both halves; drawing
    /// O3 and M4: "Results on the left, the mail of the selected result on the right"). Opening the search takes the root's path back to the
    /// inbox drawn as the search (PhoneRoutes.swift: openSearch), so with no first result (no word, no match, words being typed) nothing was
    /// opened and the right half drew the search a second time, its own foot field 58 points under the list pane's. With no result the right
    /// half holds the mail it held before the search opened (the kept mail, else the focused row), opened as the preview opens a result; a
    /// preview of a result that is no longer first goes back to it; a mail the person opened stays.
    static func holdTheMail(_ m: AppModel) {
        let panes = DuoPanesState.shared, thread = ThreadPhoneState.shared
        panes.note("DuoPanesActs.holdTheMail")
        guard m.overlay == nil || m.overlay == ThreadPhoneState.overlayId else { return }
        // the mail open before the search began, else (no record: the search began with no mail on the right) the kept one, else the focus
        guard let held = panes.beforeSearch ?? panes.kept ?? m.focusedMessageId else { return }
        if m.overlay == ThreadPhoneState.overlayId {
            let shown = thread.target(m)
            // a mail the PERSON opened during the search (not the preview's, not the held one) becomes the kept one and stays
            if let shown, shown != held, shown != panes.previewing { panes.beforeSearch = shown; return }
            // the held mail already on the right: kept, and its marks cleared if the preview had handed it a passage (no result now: nothing marked)
            if shown == held {
                panes.previewing = held
                guard let h = panes.handed, h.messageId == held, h.passage != nil else { return }
            }
            guard let p = panes.previewing, shown == p else { return }   // a mail the person opened stays
        }
        if thread.open(messageId: held, unfolding: nil, passage: nil, in: m) { panes.previewing = held; panes.handed = (held, nil) }   // the held mail is no result: nothing marked
    }
}
