import SwiftUI

/// UNIT LV1 (the lead's continuity table of 29 Nov, rule 2: "FLAT, THE LEFT HALF IS THE PAGE THAT OPENED THE SCREEN. A screen's own pages
/// count as screens here: a page of Settings has Settings on its left, not Mailboxes"). The page that opened the screen on top is the stack
/// item under it: the root draws ONE path, each route followed by its owner's pages (PhoneStackPath.swift), so the item under a Settings page
/// is the Settings home or the page before it, under a person People, under a label's mails its label, under the mail's Files page the mail.
/// This rule answers only where PhonePanes.levelAbove has nothing to say (a page on top, or a route with no row there: add account, Settings
/// AI, a new message not started from a mail or the list); every row levelAbove holds keeps its answer. Phone code the Mac only compiles: its
/// callers are the DuoPanes part's files (framelook FL687).
@MainActor
enum DuoPanesOpener {
    /// One item of the root's path, read WITHOUT PhoneRegistry.stackPath (that call gives the path's tokens: framelook FL674).
    enum Item: Equatable { case mailboxes, route(PhoneRoute), page(owner: String, AnyHashable) }

    /// The stack's items as the root draws them: each stacked route (a cover on top is not on the stack), then its owner's pages.
    static func items() -> [Item] {
        var out: [Item] = []
        for r in PhoneCover.stacked(PhoneRouter.shared.nav.path) {
            out.append(.route(r))
            out += PhoneRegistry.pages(of: r.surfaceName).map { .page(owner: r.surfaceName, $0) }
        }
        return out
    }

    /// The opener: the item under the top on the two panes drawn (the list shown, no sheet, no search, no reply), when the top is a page or a
    /// route levelAbove has no row for; Mailboxes under a first item. Nil everywhere else: today's left half.
    static func item(_ m: AppModel) -> Item? {
        let panes = DuoPanesState.shared
        guard panes.drawn, !panes.listHidden, DuoPanesActs.arrangementNow() == PhoneArrangementRule.twoPanes, m.overlay != DuoPanesActs.replyOverlay,
              PhoneRouter.shared.nav.sheet == nil, !SearchPhoneModel.shared.active else { return nil }
        let all = items()
        guard let top = all.last else { return nil }
        switch top {
        case .page: break
        case .route(let r): guard PhonePanes.levelAbove(r.surfaceName) == nil, r != .inbox else { return nil }
        case .mailboxes: return nil
        }
        return all.count >= 2 ? all[all.count - 2] : .mailboxes
    }

    /// The left half's word for the opener (`rows iphone-duo.panes` `left`): "mail" when it is the mail (its Files page, a preview), "mailboxes"
    /// for Mailboxes (the pane's own drawing, DuoPanesView), "opener" for any other screen or page; nil with none.
    static func word(_ m: AppModel) -> String? {
        switch item(m) {
        case nil: return nil
        case .mailboxes?: return "mailboxes"
        case .route(let r)? where r.isThread: return "mail"
        default: return "opener"
        }
    }

    /// The pane's mail slot holds the opener (the mail or another screen): the list steps aside under it, as under the reply's mail.
    static func holds(_ m: AppModel) -> Bool { word(m) == "opener" || word(m) == "mail" }

    /// `rows iphone-duo.panes` `opener`: the item's word, a route's surface or `<owner>/<page>`; "" with none.
    static func served(_ m: AppModel) -> String {
        switch item(m) {
        case nil: return ""
        case .mailboxes?: return MailboxesKeys.surface
        case .route(let r)?: return r.surfaceName
        case .page(let owner, let v)?: return owner + "/" + String(describing: v.base)
        }
    }

    /// What the pane's mail slot draws: the opener through the root's own drawing doors, else the mail as before (the reply's, O2). The path's
    /// watch stands OUTSIDE the switch, so it keeps its identity while the opener changes kind (a route, then a page) in the cut's own pass.
    static func view(_ m: AppModel) -> some View {
        slot(m).onChange(of: keys()) { was, now in pathChanged(was, now) }
    }

    @ViewBuilder private static func slot(_ m: AppModel) -> some View {
        switch item(m) {
        case .route(let r)? where !r.isThread: drawn(PhoneRegistry.view(for: r))
        case .page(let owner, let v)?: drawn(PhoneRegistry.pageView(owner: owner, v))
        default: ThreadPhoneScreen()
        }
    }

    /// A screen under the top (PhoneTopLine: it draws no sheet or overlay of its own) in one named container; a touch in it is the cut's.
    private static func drawn(_ v: AnyView) -> some View {
        v.environment(\.phoneOnTop, false)
            .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-duo.pane.opener")
            .simultaneousGesture(DragGesture(minimumDistance: 0).onChanged { _ in MainActor.assumeIsolated { touchBegan() } }.onEnded { _ in MainActor.assumeIsolated { touchEnded() } })
    }

    // ---- THE CUT (the lead, 29 Nov 16:2x): a row touched in the opener runs its own part's act, which APPENDS a page (SettingsPhoneState.open,
    // PeoplePhoneState.push, LabelsContactsPhoneState.push). Nothing goes deeper than the right half: when the root's path grows by exactly
    // one right after a touch here, the item that stood under the new top (the page the right half showed) is taken out, so the touched
    // row's page takes the right half and the stack's depth is unchanged. Quiet: the stack's own quiet transaction (PhoneStackPace.quietPush,
    // PhoneRootStack's `.transaction`) holds from the touch until the flag clears, so neither the push nor the removal slides; the new top
    // keeps its token (PhoneStackTokens.drop), so it is not made anew.

    /// The touch's flag: set at the touch's start, cleared at the path's first change after it or one push's time after its end.
    private(set) static var touched = 0
    private static var quietByUs = false
    /// Served counts for the driven cases: cuts made, touches that changed nothing.
    private(set) static var cuts = 0
    private(set) static var idleTouches = 0

    /// The keys of the path now, in the root's form (PhoneStackPath.stackPath's keys, without tokens).
    static func keys() -> [PhoneStackTokens.Key] {
        items().map { item in
            switch item {
            case .route(let r): .route(PhoneThreadInPlace.stackForm(r))
            case .page(let owner, let v): .page(owner, v)
            case .mailboxes: .route(.inbox)
            }
        }
    }

    /// A touch began in the opener (the drag's first change; a socket's touch door calls the same).
    static func touchBegan() {
        guard touched == 0 else { return }
        touched = Int(Date().timeIntervalSince1970 * 1000)
        if !PhoneStackPace.shared.quietPush { PhoneStackPace.shared.quietPush = true; quietByUs = true }
    }

    /// The touch ended: the row's act may still run after this (no order between a Button and a gesture), so the flag lives one push's time.
    static func touchEnded() {
        let mark = touched
        guard mark != 0 else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + PhoneFrameMotion.pushSeconds) {
            guard touched == mark else { return }
            idleTouches &+= 1
            clear()
        }
    }

    /// The path changed: with the flag up and the path grown by exactly one at its top, the item under the new top goes; any other change
    /// only clears the flag.
    static func pathChanged(_ was: [PhoneStackTokens.Key], _ now: [PhoneStackTokens.Key]) {
        guard touched != 0 else { return }
        defer { clear() }
        // LV1b (the lead, 17:2x): the growth stands UNDER the top (a route stands after its own screen's pages: Settings AI over Settings'
        // pages): the top route leaves, so the touched row's page stands on top; the items under it keep their tokens (a common prefix)
        if now.count == was.count + 1, now.last == was.last, was.count >= 2, case .route(let top)? = items().last {
            var path = PhoneRouter.shared.nav.path
            if let i = path.lastIndex(of: top) { path.remove(at: i); PhoneRouter.shared.pathChanged(path); cuts &+= 1 }
            return
        }
        guard now.count == was.count + 1, Array(now.prefix(was.count)) == was, was.count >= 2 else { return }
        let gone = was[was.count - 1]
        let all = items()
        guard all.count == now.count else { return }
        PhoneStackTokens.drop(gone)
        switch all[all.count - 2] {
        case .route(let r):
            var path = PhoneRouter.shared.nav.path
            if let i = path.lastIndex(of: r) { path.remove(at: i); PhoneRouter.shared.pathChanged(path) }
        case .page(let owner, _):
            let before = all.prefix(all.count - 2).filter { if case .page(let o, _) = $0 { o == owner } else { false } }.count
            var pages = PhoneRegistry.pages(of: owner)
            if before < pages.count { pages.remove(at: before); PhoneRegistry.setPages(of: owner, pages) }
        case .mailboxes: return
        }
        cuts &+= 1
    }

    /// The lead's rule 4: the side pane leaves (the Duo closes): the inbox's menu and confirm raised beside it close, unless the list is on top.
    static func closeLeftOverlays() {
        guard PhoneRouter.shared.nav.top != .inbox else { return }
        InboxPhoneState.shared.filterMenu = false
        InboxPhoneState.shared.blockAsk = nil
    }

    private static func clear() {
        touched = 0
        guard quietByUs else { return }
        quietByUs = false
        DispatchQueue.main.async { PhoneStackPace.shared.quietPush = false }   // after the pass that drew the removal
    }
}
