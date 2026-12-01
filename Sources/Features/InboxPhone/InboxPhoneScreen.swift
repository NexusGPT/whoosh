import SwiftUI

/// The iPhone inbox (layout D, look S1; screens 9 to 15 and 8c of the accepted drawing): paper list, glass only on what floats.
/// Every state draws its own screen: no account (8c), the engine down, a tab with nothing waiting, a filter with no match, the stored
/// list with no network (14). The rows are read from the local store, so there is no loading state: no read waits on the network.
public struct InboxPhoneScreen: View {
    var onBack: () -> Void = {}
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.phoneFrame) private var frame
    /// False while this inbox lies under the stack's top (the opened Duo keeps it under the open mail beside the list pane's own inbox):
    /// then it draws none of its overlays or sheets, so each is drawn once (root/frame 583a9bd62).
    @Environment(\.phoneOnTop) private var onTop
    /// The pane this inbox is drawn in (the opened Duo's list half), noted before an act so the frame's capsule shows there.
    @Environment(\.phonePane) private var pane; @State private var place = ScrollPosition(edge: .top)   // M1: the list's place, set to the other list's at rest
    /// The screen's bottom edge in global points: with the paper ground the frame lays under its foot bar (PhoneFrameState.ground), it places
    /// the capsule above the foot (driven at 651f35a1d: the capsule was drawn at y 796 to 840, under the foot bar).
    @State private var selectBarTop: CGFloat = 0   // the selection bar's top (global), for its opaque ground
    @State private var emptyTop: CGFloat = 0       // the top of the list's place (global), for an empty block's room
    @State private var plusWidth: CGFloat = 0      // the closed Duo's "+N" group alone, measured: the title line keeps it free (reserve)
    private let m = AppModel.shared
    private let state = InboxPhoneState.shared
    private let network = InboxPhoneNetwork.shared

    public init(onBack: @escaping () -> Void = {}) { self.onBack = onBack }

    public var body: some View {
        let _ = (PhoneBodies.ran(.inbox), Self.printChangesOnTestCopy())   // unit R2.2: this body's runs in the turn; I2.1: what made it run (a test copy's log)
        let rows = state.rows(m)
        // Engine reads of one drawing: syncStates once (the sync line, the tiles' sign-in mark, the offline line). The rows, counts and accounts
        // come from the last refresh (AppModel), which read each once; a filter's own query is read once per list change (InboxPhoneFilterRead).
        let states = phoneStates
        let failing = InboxPhoneProbe.failing(states)
        let accounts = InboxPhoneProbe.marks(m, failing: failing)
        let tiles = Dictionary(accounts.map { ($0.id, InboxPhoneProbe.rowMark($0)) }, uniquingKeysWith: { a, _ in a })   // the mail lines' emblems
        // The tabs as the Mac names them (PinnedTabs: the views' and built-in labels' names through the catalogue), read once per drawing.
        let strip = InboxPhoneLines.tabStrip(m)
        // A view's tab (Primary, All) carries no count; a label's tab does (drawing k.mjs `tabs`: "Primary" and "All" with "", the labels with theirs).
        // With no account (8c) no tab carries a count: there is no mail of an account to count.
        let tabs = strip.map { (id: $0.id, title: $0.name, unread: $0.isView || accounts.isEmpty ? 0 : $0.unread) }
        // The list's title, read once per drawing and only where it is drawn (unit M2.5): the head, unless it shows the closed Duo's selected count,
        // and an empty list of its own's line (M2.3). The closed Duo's title line reads its own copy, as before.
        let title = !duoSelect || (rows.isEmpty && InboxPhoneLines.ownList(m)) ? state.title(m) : ""
        // The screen's foot and its bottom safe inset READ AT LAYOUT TIME from a reader around the screen, never kept (the Duo rules, rule 9,
        // safe-area-task.md:163-167: "never store an inset"); the phone's edge is the screen's foot plus that inset.
        // Unit S9.4 (ruling S9.9): the list, built ONCE here while it has rows (no empty block, so no room); the reader only places that value
        let list = { (room: CGFloat?) in
            ScrollView {
                VStack(spacing: 0) {
                    // closed Duo, select mode (d.mjs:70 `dhead("3 selected", "", Select all)`): the heading is the count, Select all at its right
                    InboxPhoneHead(title: duoSelect ? Words.text("%lld selected", state.selected.count) : title, syncWords: duoSelect ? "" : InboxPhoneLines.headerLine(m),
                                failing: nil, tabs: tabs.map { InboxHeadTab(id: $0.id, title: $0.title, unread: $0.unread) }, current: m.tab,   // no sign-in line: drawn on no board (lead, 20 Nov); drawing 17 shows it; I2.2: a value, the tab's act inside
                                tabsOnly: InboxPhoneTop.listHalf(frame),   // the upright split's list half: the tabs alone (O4 `.dbp`)
                                reserve: headMarks ? plusWidth + WhooshSpacing.s8 + InboxDrawn.headFitSlack : 0).equatable()   // the closed Duo: "+N" keeps its place, the count moves first; I2.2: runs when its values change
                        // Select all ends the title line, on the title's baseline (`.dhead .dr`: the heading's own line, no second count)
                        .overlay(alignment: Alignment(horizontal: .trailing, vertical: .firstTextBaseline)) {
                            if duoSelect { InboxPhoneTop.selectAll(state, m).padding(.trailing, PhoneMetrics.gutter) }
                        }
                        // `iphone-inbox.head`, from the screen on top only: local25 served a second, unshown copy's box (x -233, y -327)
                        .overlay(alignment: .top) { if onTop && !InboxPhoneTop.listHalf(frame) { InboxPhoneHeadBox() } }
                        .overlay(alignment: .top) {
                            if headMarks {   // C1: the emblems end the title line, never over it
                                InboxPhoneHeadLine(title: state.title(m), line: InboxPhoneLines.headerLine(m),
                                                   accounts: InboxPhoneProbe.topMarks(accounts, picked: state.picked))
                            }
                        }
                        // the emblem group's width (InboxPhoneHeadLine), read AFTER the overlay that sets it (before it the reserve stayed 0, local38 Duo)
                        .onPreferenceChange(InboxHeadReserve.self) { plusWidth = $0 }
                        .padding(.top, InboxPhoneTop.listHalf(frame) && !state.selecting ? 0   // the tabs are the half's first line
                                 // the closed Duo: none of this part's own; the frame's head carries the Duo's top air 44 (PhoneHead.closedDuo, E1.1). Red
                                 // on the local38 Duo: 12 here on top of it, the title and every line after it 12 lower than drawn
                                 : InboxPhoneTop.columnHoldsKeys(frame, selecting: state.selecting) || duoSelect ? 0 : titleTop)
                    if let f = state.filter { InboxPhoneFilterChip(word: InboxPhoneFilterRead.word(m, f, account: state.filterAccount)) { state.pick(nil) } }
                    if network.offline { InboxPhoneBanner(lastSync: InboxPhoneNetwork.lastSync(states)) }
                    Color.clear.frame(height: 0)   // where an empty block starts (its room runs to the screen's foot)
                        .onGeometryChange(for: CGFloat.self) { [noRows = rows.isEmpty] g in noRows ? g.frame(in: .global).minY : 0 } action: { emptyTop = $0 }
                    content(rows, title: title, noAccount: accounts.isEmpty, tiles: tiles, room: room)
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneDuoTopBand(InboxPhoneActs.surface, ground: PhoneGround.list)   // E2.9, E2.18: the band's edge and the Duo's top band follow this list's top
            // unit G1.2: the list's scroll place for the socket (`rows iphone-inbox.scroll`), the screen on top only, into a plain store no view reads
            .onScrollGeometryChange(for: InboxScrollPlace.self) { InboxScrollPlace($0) } action: { _, now in if onTop { InboxPhoneScroll.note(now) } }.scrollPosition($place).onScrollPhaseChange { _, now, c in if now == .idle { DuoPanesLineOpen.shared.rested(pane, y: c.geometry.contentOffset.y + c.geometry.contentInsets.top) } }   // M1: a rest hands this list's place to the other list
            .refreshable { await state.pull(m) }   // unit P2: the mark stays while the server check runs, then the store is read again
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { DuoPanesLineOpen.shared.listBox($0, pane: pane) }.onChange(of: DuoPanesLineOpen.shared.ask(for: pane)) { _, a in if let a { var t = Transaction(); t.disablesAnimations = true; withTransaction(t) { place.scrollTo(y: a.y) } } }.overlayPreferenceValue(DuoLineAnchor.self) { DuoLineAnchorReader(anchor: $0, pane: pane) }.accessibilityIdentifier("iphone-inbox.list") }   // M1: the scroll view's box, the other list's place, the published line
        let built = m.host.kind == .unavailable || accounts.isEmpty || rows.isEmpty ? nil : list(nil)   // the room: content's empty blocks only (a superset)
        GeometryReader { g in
        let bottom = g.frame(in: .global).maxY
        let inset = g.safeAreaInsets.bottom
        ZStack(alignment: .bottom) {
            PhoneGround.list.ignoresSafeArea(.container)   // not the keyboard: the search overlay keeps its field above the keys (search part, r3)
            built ?? list(emptyRoom(bottom: bottom, inset: inset))   // S9.4: ONE expression of one type, so one identity across rows and empty
            // The ground under the foot keys is the frame's (PhoneFootGround, opaque on the bar's box); in select mode the frame draws no foot, and the bar its own
            if ownSelectBar { InboxPhoneSelectGround(barTop: selectBarTop, phoneFoot: bottom + inset) }
            // The undo capsule is the frame's (PhoneUndoHost, root/frame 991cd36b5): this screen's state is its source (InboxPhoneRegistration).
            VStack(spacing: WhooshSpacing.s12) {
                // The foot bar is the frame's; selecting on a plain phone, this screen's bar takes the foot (closed Duo: the keys in the column, InboxPhoneKeys.selection)
                if ownSelectBar {
                    InboxPhoneSelectBar(state: state, m: m)
                        .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minY } action: { selectBarTop = $0 }
                }
            }
            .padding(.bottom, selectBarRoom(inset: inset))
        }
        .onChange(of: bottom + inset, initial: true) { _, foot in state.phoneFoot = foot }   // served for the empty block's check
        }
        .overlay(alignment: .top) { InboxPhoneTop(state: state, accounts: InboxPhoneProbe.topMarks(accounts, picked: state.picked), onMailboxes: onBack) }
        .overlay(alignment: .topTrailing) { if onTop { InboxPhoneFilterMenu(state: state, m: m) } }
        .overlay { if onTop { peek(rows) } }
        .overlay { if onTop, let address = state.blockAddress(m) { InboxPhoneBlockConfirm(state: state, address: address, m: m).onAppear { InboxOverlaysDrawn.confirms += 1 }.onDisappear { InboxOverlaysDrawn.confirms -= 1 } } }
        .overlay {
            if state.selecting && state.labelSheet && onTop {
                // duo-panes: how many drawn copies of the sheet are on screen (the opened Duo draws the list beside the stack's own inbox)
                InboxPhoneLabelSheet(state: state, m: m).onAppear { state.labelSheetDrawn += 1 }.onDisappear { state.labelSheetDrawn -= 1 }
            }
        }
        // Search opens in place: the screen is drawn over this one, which stays alive under it (and under a thread pushed from a result).
        // D2-S: on the two panes only in the half that holds the search (PhonePanes.searchHalf): its field drawn once
        // B2.1 (unit B2): on ONE pane the search stays drawn under a page pushed over it (the same screen, covered: nothing swapped when the page
        // leaves, the results' scroll place kept); the two panes and the upright split keep the onTop rule (there this inbox stands beside the
        // pane's own list, and a second search would be drawn)
        .overlay { InboxSearchLayer(onTop: onTop, searchStaysUnder: searchStaysUnder, pane: pane) }   // unit S4.1: the search's layer reads `active`, never this body
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.peek)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.blockAsk)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.labelSheet)
        // The inbox writes no surface word: the router is its one writer (PhoneRouter.settle, after every stack move; root/frame 791855041).
        // Its own appear wrote it back to iphone-inbox on the opened Duo while the mail on the right was the top (overlay iphone-thread).
        .task { network.start(m) }
        .task(id: network.watchesFixture(m)) {
            // A test copy only: the test engine's network door posts no event, so the door is re-read while the inbox is up, once per
            // INTERACTION_COMMIT_MS: the banner follows the door within the commit budget.
            guard network.watchesFixture(m) else { return }
            while !Task.isCancelled {
                network.readFixture(m)
                try? await Task.sleep(for: .milliseconds(WhooshConstants.INTERACTION_COMMIT_MS))
            }
        }
    }

    /// Unit A2.5: the sync states the job read with the accounts; the body reads no store on the phone.
    private var phoneStates: [SyncState] {
        #if os(iOS)
        return PhoneListFacts.shared.syncStates
        #else
        return m.core.syncStates()
        #endif
    }

    /// Unit A2.2: the rows of the scope on screen are known (kept or landed).
    private var rowsKnown: Bool {
        #if os(iOS)
        return PhoneListFacts.shared.rowsKnown
        #else
        return true
        #endif
    }

    @ViewBuilder private func content(_ rows: [InboxRow], title: String, noAccount: Bool, tiles: [String: PhoneAccount], room emptyRoom: CGFloat?) -> some View {
        let _ = PhoneBodies.ran(.list)   // unit R2.2: this body's runs in the turn
        if m.host.kind == .unavailable {
            PhoneEmpty(symbol: "exclamationmark.triangle", title: Words.text("Mail is not available"),
                       line: Words.text("The local engine did not start. Your mail stays on the server."), badge: true, room: emptyRoom)
                .onAppear { PhoneActLog.markEmpty() }   // unit A2r1.2: empty_ms
        } else if !rowsKnown {
            Color.clear.frame(height: 0)   // unit A2.2: the list's ground, no empty words before the scope's first landing
        } else if noAccount {
            PhoneEmpty(symbol: nil, title: Words.text("No account yet"), line: Words.text("Add one to fill this inbox."),
                       key: (Words.text("Add account"), "iphone-inbox.add-account", { _ = InboxPhoneProbe.addAccount() }), room: emptyRoom)
                .onAppear { PhoneActLog.markEmpty() }
        } else if rows.isEmpty, state.filter != nil {
            PhoneEmpty(symbol: "line.3.horizontal.decrease", title: Words.text("No match"), line: Words.text("Clear the filter to see every mail."),
                       badge: true, room: emptyRoom)
                .onAppear { PhoneActLog.markEmpty() }
        } else if rows.isEmpty {
            let words = InboxPhoneLines.emptyWords(m, title: title)   // unit M2.3: a mailbox's own line, never the inbox's
            PhoneEmpty(symbol: "checkmark", title: words.title, line: words.line, badge: true, room: emptyRoom)
                .onAppear { PhoneActLog.markEmpty() }
        } else {
            // the list's top line across the whole width, under the tabs (drawn `.list{border-top:1px solid var(--line)}`, index.html); the same
            // hairline as the rows' own (PhoneRow)
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2).frame(maxWidth: .infinity)
                .whooshAx("iphone-inbox.list.line")
            LazyVStack(spacing: 0) {
                ForEach(Array(rows.enumerated()), id: \.element.messageId) { i, r in
                    InboxPhoneLine(r: r, i: i, a: tiles[r.accountId] ?? InboxPhoneProbe.rowMark(InboxPhoneProbe.mark(r.accountId, m)), selecting: state.selecting,
                                   selected: state.selected.contains(r.messageId), swipes: state.swipes, pane: pane, beside: frame.mailBeside).equatable().transition(.opacity)   // S11: runs when its values change
                }
            }
            .animation(reduceMotion ? nil : WhooshMotion.archiveCollapse, value: rows.map(\.messageId))
            .onChange(of: rows.map(\.messageId)) { was, now in InboxPhoneListIds.note(was, now) }   // D5.12: each change of the list's ids, counted
            .onAppear { PhoneActLog.markList(rows: rows.count) }   // unit U2: the list's first drawn lines (the start line, once per launch)
        }
    }

    @ViewBuilder private func peek(_ rows: [InboxRow]) -> some View {
        if let id = state.peek, let i = rows.firstIndex(where: { $0.messageId == id }) {
            InboxPhonePeek(row: rows[i], place: InboxPhoneProbe.peekPlace(rows[i], in: m), items: InboxPhoneActs.rowMenu(rows[i], index: i, in: m)) { state.peek = nil }
        }
    }

    /// From the list's place to the phone's edge (`.empty` is laid in the phone's whole height less the foot's 120).
    private func emptyRoom(bottom: CGFloat, inset: CGFloat) -> CGFloat? { emptyTop > 0 && bottom > emptyTop ? bottom + inset - emptyTop : nil }
    /// The closed Duo's title line carries the emblems (the column holds the inbox's keys, an account exists).
    private var headMarks: Bool { InboxPhoneTop.columnHoldsKeys(frame, selecting: state.selecting) && !m.accountList.isEmpty }
    /// B2.1: one pane (the phone, the closed Duo): the stack's inbox is the only list drawn, so its search stays under a pushed page.
    private var searchStaysUnder: Bool { frame.arrangement != PhoneArrangementRule.twoPanes && frame.arrangement != PhoneArrangementRule.uprightSplit }
    private var ownSelectBar: Bool { state.selecting && onTop && !InboxPhoneKeys.inColumn(frame) }
    private var duoSelect: Bool { state.selecting && InboxPhoneKeys.inColumn(frame) }
    /// The title's top: the phone's top row, or on the opened Duo's list pane its own (duo.css `.dpl>.top{height:56px}`). The pane's shorter
    /// title block (`.dpl .ttl{height:46px}`) is the frame's own PhoneTitleLine's since root/frame ae9f420b5, so nothing is taken here.
    private var titleTop: CGFloat { pane == "list" ? PhoneMetrics.paneTopLine - PhoneHead.airAdded(frame) : PhoneMetrics.titleTop }   // E1.2: under its keys, as before
    /// The selection bar's own place: `.sel5{bottom:42px}` from the phone's edge (the screen's foot sits on the safe area).
    private func selectBarRoom(inset: CGFloat) -> CGFloat { ownSelectBar ? max(InboxDrawn.selectBarBottom - inset, 0) : 0 }

}

/// Unit S4.1 (the lead's order of 28 Nov; unit S3: the inbox's whole body ran again at each open and close of the search, because it read the
/// search's `active` for this overlay): the search's layer over the inbox, a view of its own, so only it reads `active`. The same gate (the
/// screen on top, the one-pane rule, PhonePanes.drawsSearch), the same transition and the same animation value as before.
struct InboxSearchLayer: View {
    let onTop: Bool
    let searchStaysUnder: Bool
    let pane: String?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let searchModel = SearchPhoneModel.shared

    var body: some View {
        Group { if searchModel.active && (onTop || searchStaysUnder) { if PhonePanes.drawsSearch(in: pane) { PhoneSearchBackLayer { SearchPhoneScreen(covered: !onTop) }.transition(.opacity) } } }
            .animation(reduceMotion ? nil : WhooshMotion.newRow, value: searchModel.active)
    }
}
