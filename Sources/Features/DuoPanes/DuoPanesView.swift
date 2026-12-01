import SwiftUI

/// The arrangement `two-panes` (drawing iphone-duo-s1 O1 and O2) in THE ONE-STACK FORM (the lead's decision of 21 Nov; the root's contract,
/// Sources/App/PhoneSideStack.swift, root/frame 2967083e0): the part gives only the SIDE PANE, the list on the left (or, while the reply is up,
/// the mail it answers: O2), beside the root's ONE stack, which the root lays in the rest of the space and never rebuilds across the Duo's
/// opening and closing. The part names the stack's half ("mail", `iphone-duo.pane.mail`) and starts the send wave over both halves (`overlay`);
/// the stack's half is the closed screen point for point (its foot row and keys are the frame's: the part draws no foot under it); the side
/// pane draws its own ground and the hairline on its fold edge. The widths come from the space
/// the root hands the arrangement, never from a device's size. With the fold's band injected (DuoFoldInputs), the gap IS the band (O5).
@MainActor
enum DuoPanesSidePane {
    /// The side pane for a space (PhoneRegistry.addArrangement(..., side:)): the list's half, the gap, the slots of the stack's half. Hide list:
    /// size 0 (the stack takes the whole space). Read on every draw of the root, so the size follows the space and Hide list at once.
    static func pane(_ space: CGSize) -> PhoneSidePane {
        DuoPanesState.shared.note("DuoPanesSidePane.pane")   // the root's pass that builds the side pane
        let app = DuoPanesLayout.app(space)
        // THE BOXES OF THE OPENED DUO AT EVERY ANGLE (ruling D1.1, the lead, 24 Nov: the screen that filled the closed Duo stays in its half,
        // in the same places, from half open to open): only the TEST'S band (`--fold-band`, O5) moves the panes; the hinge's middle band never
        // does, it only keeps the list's own content clear of the fold (`foldClear`, D1.3)
        let band = DuoFoldInputs.launch.band
        let column = DuoPanesLayout.column(PhoneFrameState.shared.context)
        let list = DuoPanesLayout.widths(app, band: band, column: column).list
        let size: CGFloat = DuoPanesState.shared.listHidden ? 0 : list
        let gap = DuoPanesLayout.gap(band, app: app.width, list: list, column: column)   // the stack gets the closed screen's width
        let clear = DuoPanesLayout.foldClear(DuoFoldInputs.band(for: space), list: size)
        return PhoneSidePane(edge: .leading, size: size, gap: gap,
                             view: AnyView(DuoPanesSide(space: space, app: app, size: size, gap: gap, foldClear: clear)),
                             leaving: DuoPanesMotion.closing, stackPane: "mail", stackId: "iphone-duo.pane.mail",
                             overlay: AnyView(DuoPanesWave()))
    }
}

/// The side pane: the list (or the mail while the reply is up), its veil on the opening and the closing, its ground, the hairline on its fold edge.
/// Built from small typed pieces: one long view expression could not be type-checked in reasonable time (the lead's type check, 09:21).
struct DuoPanesSide: View {
    let space: CGSize
    /// The app's own box (DuoPanesLayout.app), served as `app_w`.
    let app: CGSize
    /// The contract's size and gap of this pane (PhoneSidePane): B's travel is one pane over, `size + gap`.
    let size: CGFloat
    let gap: CGFloat
    /// The list's room kept clear of the hinge's band at its trailing edge (DuoPanesLayout.foldClear): 0 fully open and on the test's band.
    var foldClear: CGFloat = 0
    private let m = AppModel.shared
    private let panes = DuoPanesState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// A4: true while the root takes the side pane away (its removal transition, DuoPanesMotion.closing); the stack stays.
    @Environment(\.duoPanesClosing) private var closing
    /// A2: the list arrives from the fold on the opening when the closed screen showed a mail (the stack's half only moves, the root's); with the
    /// list on top the root veils the stack's half instead (PhoneSideStack) and the list stays. True until it settled. Set when the root inserts
    /// the side pane (the arrangement turned two panes, never a size number: A5), so the first frame at the new size already stands at the fold.
    @State private var entering: Bool
    /// The edge swipe back to Mailboxes (the lead's ruling, 21 Nov): how far the finger has taken the list toward the right, and whether this
    /// touch began at the pane's leading edge (SwipeMetrics.edgeGuard); a line's own swipe starts further in and is untouched. ONE source of
    /// truth for the list's offset: a plain state the finger sets and the lift animates on from where it is (a gesture state falls to zero at
    /// the lift before the ending movement starts: the 22:35 film's frame 71, the list back at its place for one picture).
    @State private var dragX: CGFloat = 0
    @State private var swiping = false
    /// The finger's liveness, the system's own: true only while the finger is down; SwiftUI drops it to false on an end AND on a cancel (a call,
    /// the hinge, a second finger, the app leaving), which never calls `onEnded`. It never carries the offset (that is `dragX`).
    @GestureState private var fingerDown = false

    init(space: CGSize, app: CGSize, size: CGFloat, gap: CGFloat, foldClear: CGFloat = 0) {
        self.space = space
        self.app = app
        self.size = size
        self.gap = gap
        self.foldClear = foldClear
        // RULING D2: opened on the list, the list keeps the right half (no veil of the root's) and Mailboxes, the level above, arrives from the
        // fold in this half, as the list does beside a mail
        _entering = State(initialValue: AppModel.shared.overlay != nil || DuoPanesActs.mailboxesAbove(AppModel.shared))
    }

    /// The test's band (O5): the gap is the band, no hairline drawn in it. The hinge's band keeps the hairline (D1.1: the opened layout).
    private var band: DuoFoldBand? { DuoFoldInputs.launch.band }
    private var gapStyle: AnyShapeStyle { band == nil ? AnyShapeStyle(WhooshPalette.separator) : AnyShapeStyle(Color.clear) }

    var body: some View {
        let _ = PhoneBodies.ran(.panes)   // unit R2.2: this body's runs in the turn
        content
            .onAppear(perform: appeared)
            .task { await DuoPanesWave.warm() }   // the cyber wave's warm-up when the side pane appears (the opened Duo), never at launch
            // the panes' `drawn` and Mailboxes are the arrangement's (DuoPanesWatch): an old side pane that leaves AFTER a new one appeared
            // (a fast close and open) must not clear them (1fce27de8: the Mailboxes door refused after the test tool's close and open)
            .onDisappear { settleSwipe() }
            .onChange(of: space) { _, now in panes.setSpace(now) }
            .onChange(of: app) { _, now in panes.setApp(now) }
            .onChange(of: DuoPanesActs.leftHoldsTheMail(m)) { _, now in
                // B1, B3; at a send (the frame's send cut) no movement runs: the record says "none"
                panes.started(now ? .replyIn : .replyOut, reduceMotion: reduceMotion || PhoneSendCut.now)
                if now { panes.sideMailboxes = false; settleSwipe() }   // the pane takes the mail: Mailboxes and a half swipe leave it
            }
            .onChange(of: SearchPhoneModel.shared.active) { _, now in if now { panes.sideMailboxes = false; settleSwipe() } }   // the pane takes the search
            .onChange(of: panes.listHidden) { _, _ in settleSwipe() }   // Hide list
            .onChange(of: panes.resets) { _, _ in settleSwipe() }   // the fixture reset
            // D5.1 (unit D5): THE LIST FOLLOWS THE FINGER'S POP of the mail beside it: the travel the frame hands (DuoPanesState.popTravel, 0 to 1)
            // goes into the one offset the list reads, while this pane's own edge swipe is not running; at the pop's end in the transition's own
            // remaining time (D5.2, `popAnimation`), on a move at once
            .onChange(of: panes.popTravel) { _, now in if !swiping { withAnimation(reduceMotion ? nil : panes.popAnimation) { dragX = now * DuoPaneDrag.shared.size(size, PhoneArrangementRule.twoPanes) } } }   // D1a: the list's width as it stands
            // the router's change after a finished pop shows Mailboxes: the list stands at the pane's width by its own rule, the travel rests
            .onChange(of: DuoPanesActs.left(m) == "mailboxes") { _, now in if now { panes.popRested() } }
            // the finger is gone and this drag's own end did not run (it runs first, in the same turn, on a lift): a touch taken away settles
            // as a cancelled swipe, the list returning from where it was left
            .onChange(of: fingerDown) { _, down in if !down { Task { @MainActor in if swiping { settleSwipe(counted: true) } } } }
            .modifier(DuoPanesFollow(m: m))
    }

    /// How far the list's clip reaches past the foot's laid box to the bar's drawn top (see listBody), from the bottom safe inset READ AT
    /// LAYOUT TIME where the pane stands (the skill's rule 9, safe-area-task.md:163-167: never store an inset): 0 with no foot or a raised one.
    private func listReach(_ bottomInset: CGFloat) -> CGFloat {
        guard let surface = DuoPanesActs.listFoot(m), let keys = PhoneFrameKeys.keys(for: surface), keys.field != nil, !keys.findRaised else { return 0 }
        return max(0, bottomInset - PhoneMetrics.duoFootDrop)
    }

    @ViewBuilder private var content: some View {
        if panes.listHidden {   // Hide list: size 0, nothing drawn; the stack takes the whole width
            Color.clear
        } else {
            listPane
        }
    }

    /// The pane's own geometry at layout time (a reader around the whole pane, outside the foot's inset): its bottom safe inset gives the
    /// list's reach; nothing kept.
    private var listPane: some View {
        GeometryReader { g in
        let _ = PhoneBodies.ran(.listpane)   // unit R2.2: this body's runs in the turn
        leftContent
            // D1.3: the list's text and keys stand clear of the hinge's band (0 fully open), the change in the panes' spring
            .padding(.trailing, foldClear)
            .animation(DuoPanesMotion.animation(reduceMotion), value: foldClear)
            .modifier(veil)   // A2, A4: inside the pane's clip, so it arrives from (and leaves to) the fold within its own half
            .frame(width: DuoPaneDrag.shared.inner(g.size.width), alignment: .topLeading).offset(x: DuoPaneDrag.shared.slide(g.size.width)).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)   // D1a: under 300 the list keeps 300 and slides out whole, cut by the pane's clip
            .clipShape(DuoLineLiftedClip(lifted: DuoPanesLineOpen.shared.lifted))   // M1: lifted while the line's act runs: the list travels uncut over the fold
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { panes.setListClip($0) }
            // THE LIST REACHES ITS BAR (the lead, the real opened Duo, build 2a38c1b85: the list cut 49 points above its foot's field, an empty
            // ground between; drawing M9: `.dmain{bottom:0}` under `.dfade` and `.fld.dfld{bottom:30px}`, no band). The foot's inset ends the
            // pane at the top of the box the frame LAYS on the safe edge (phoneDrawnBottom: paneBarHeight - (duoFootDrop - drop) tall), while
            // the bar is DRAWN drop above the screen's bottom: its top stands lower by the bottom safe inset less duoFootDrop. The clip is
            // carried that much further down, to the bar's drawn top; raised (the keyboard up) the bar stays in its box: no reach
            .padding(.bottom, -listReach(g.safeAreaInsets.bottom))
            // THE LIST PANE'S FOOT, OUTSIDE the pane's clip (the lead's pictures of the real opened Duo, builds 03:36 and 07:38: only the top 10
            // points of the bar showed): the bar is drawn into the bottom safe area, 30 above the screen's bottom (PhonePaneFoot `.bar`,
            // phoneDrawnBottom's ignoresSafeArea), below the pane's frame: inside the clip it was cut at the pane's bottom and the
            // pane's ground filled the rest. Here the inset still ends the list above the bar; the bar stands whole, on its own ground.
            .safeAreaInset(edge: .bottom, spacing: 0) {
                if let surface = DuoPanesActs.listFoot(m) { PhoneFramePaneFoot(surface: surface, form: .bar) }   // Mailboxes' keys while it shows
            }
            // unit B1 (the band under the list): the frame's one foot is a safe-area bar on the whole app box, drawn in the stack's half only, so its
            // height was taken off this half too; whenever this pane draws no foot of its own (B1.8: listFoot nil), it runs down to the keyboard
            .ignoresSafeArea(.container, edges: DuoPanesActs.listFoot(m) == nil ? .bottom : [])
            // A1: the side pane's own ground, edge to edge under it, drawn in the same pass, so it never shows what stands behind while the list
            // is on its way; the stack's half stands on the frame's ground (the root's)
            .background { DuoPanesMotion.ground.ignoresSafeArea(.container, edges: .all) }
            .overlay(alignment: .trailing) { hairline }
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if !DuoPaneDrag.shared.held("list", $0) { panes.setList($0) } }
            .phonePane("list")   // the frame's halves: the capsule names the half it stands in (PhonePanes)
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("iphone-duo.pane.list")
        }
    }

    /// B1, B3: on Reply the mail the reader was reading travels from the stack's half into this pane (one pane over: `size + gap`, over the
    /// list, on its own ground), while the list leaves under it toward the left edge, shifted and clearing; Cancel and Send play it back. The
    /// pane's mail is a second view of the same mail (the root's stack keeps its own and pushes the reply over it): the nearest honest form of
    /// the mail stepping aside. Keyed on what the pane holds, never on a size; nil under Reduce Motion.
    @ViewBuilder private var leftContent: some View {
        let holds = DuoPanesActs.leftHoldsTheMail(m) || DuoPanesOpener.holds(m)
        // AT A SEND (the frame's PhoneSendCut, marked at the press of a send key for its window; any other key clears it): the change back to
        // the list takes no movement, the wave being the send's own transition (the lead, 22 Nov, wave-w8): the list stands in the pane on the
        // first picture after the send. Cancel, Reply and every other change of the panes keep their movement.
        let still = reduceMotion || PhoneSendCut.now
        ZStack {
            listOverMailboxes.compositingGroup().modifier(holds ? DuoPanesMotion.listAside(still) : .rest)   // P1: kept built under the pane's mail; it steps aside as before; PF1: flattened first, Mailboxes never through the list
                .allowsHitTesting(PhoneTouchRecord.open("panes-list-under-the-mail", !holds)).accessibilityHidden(holds)
            if holds {
                DuoPanesOpener.view(m)
                    .background { DuoPanesMotion.ground.ignoresSafeArea(.container, edges: .all) }   // nothing of the list read through it
                    .zIndex(1)   // the mail travels OVER the list
                    .transition(DuoPanesMotion.mailTravel(size + gap, still))
            }
        }
        .animation(DuoPanesMotion.animation(still), value: holds)
    }

    /// Mailboxes UNDER the list, in the list's place (the lead's ruling, 21 Nov): to Mailboxes the list leaves toward the right (a pop), back it
    /// arrives from the right (a push), one pane's width, in the panes' spring (nil under Reduce Motion); each on its own ground, nothing read
    /// through. Mailboxes is built under the list from the start (covered, hidden from touch and from accessibility until it shows), so the edge
    /// swipe's first move does nothing but move the list.
    /// RULING D2 (24 Nov): Mailboxes also shows here as the LEVEL ABOVE the list the right half keeps (the Duo opened on the list); a mail
    /// opened from that list moves the list over Mailboxes into this half (the list arrives from the right, the mail in the right half), and
    /// Back plays it back (the list leaves to the right, Mailboxes under it): the same pop and push of the panes' spring, from the one rule.
    private var listOverMailboxes: some View {
        let shows = DuoPanesActs.left(m) == "mailboxes"
        return ZStack {
            MailboxesPhone().offset(x: DuoPanesLineOpen.shared.mailboxesShift)   // M1: toward the left edge under the arriving list, no shade
                .allowsHitTesting(PhoneTouchRecord.open("panes-mailboxes-hidden", shows))
                .accessibilityHidden(!shows)
            InboxPhoneScreen()
                .background { DuoPanesMotion.ground.ignoresSafeArea(.container, edges: .all) }   // Mailboxes is never read through the list
                .offset(DuoPanesLineOpen.shared.listOffset(dragX: dragX))   // M1: the ONE list: over the right half's list, in this pane, or the finger's
                .allowsHitTesting(PhoneTouchRecord.open("panes-list-under", !shows))
                .accessibilityHidden(shows)
        }
        .background(alignment: .topLeading) { DuoLineCover() }.onChange(of: shows, initial: true) { was, now in DuoPanesLineOpen.shared.follow(shows: now, was: was, reduceMotion: reduceMotion) }   // M1: Back's cover under the list; the travel follows Mailboxes shown
        .simultaneousGesture(backSwipe, including: canSwipeBack ? .all : .subviews)
    }

    /// A swipe left half way settles back: the list returns from where it was left, in one movement (nil under Reduce Motion). `counted`: a
    /// touch taken away, counted as a cancelled swipe.
    private func settleSwipe(counted: Bool = false) {
        guard swiping || dragX != 0 else { return }
        if counted && swiping { panes.sideBackCancelled += 1 }; DuoPanesLineOpen.shared.swipeEnded(closes: false)   // M1: a swipe the system cancels returns the travel and the act
        withAnimation(DuoPanesMotion.animation(reduceMotion)) {
            dragX = 0
            swiping = false
        }
    }

    /// The swipe back to Mailboxes: only on the list (not on Mailboxes, the mail or the search), only from the pane's leading edge.
    private var canSwipeBack: Bool { DuoPanesActs.left(m) == "list" }

    /// A touch that starts within SwipeMetrics.edgeGuard of the pane's leading edge follows the finger; released past the middle of the pane, or
    /// thrown past it, it ends on Mailboxes; else the list returns. The first move only moves the list (and counts the start once).
    private var backSwipe: some Gesture {
        DragGesture()
            .updating($fingerDown) { _, s, _ in s = true }
            .onChanged { v in
                if !swiping {
                    guard canSwipeBack, v.startLocation.x < SwipeMetrics.edgeGuard else { return }
                    swiping = true
                    panes.sideBackStarted += 1
                }
                if !DuoPanesLineOpen.shared.swipe(max(0, v.translation.width)) { dragX = max(0, v.translation.width) }   // the only work on a move: the list follows the finger (M1: beside a mail, the list and its clip by the finger's share)
            }
            .onEnded { v in
                guard swiping else { return }
                swiping = false
                let past = max(v.translation.width, v.predictedEndTranslation.width) > size / 2
                // RULING G1 (unit D3 round 3; the lead's s136 act O4: the swipe ended on Mailboxes beside the open mail, two levels apart): with a
                // mail in the right half the finished swipe does what the drawn way-up key does there (InboxPhoneKeys `.wayOut`,
                // PhoneRouter.showMailboxes): the mail closes, the list takes the right half, Mailboxes the left (PhonePanes.levelAbove). The list
                // the finger moved toward the right goes on to the pane's width in the same movement (the left half now shows Mailboxes); never
                // Mailboxes beside a mail
                let up = past && PhoneRouter.shared.nav.top?.isThread == true; DuoPanesLineOpen.shared.swipeEnded(closes: up)   // M1: the rest of the way in the remaining share
                // from where the finger left it: on to the pane's width (Mailboxes) or back to its place, in one movement, never through zero
                withAnimation(DuoPanesMotion.animation(reduceMotion)) {
                    if up { PhoneSwipeCut.lifted(finished: true, seconds: 0); PhoneRouter.shared.showMailboxes(); panes.sideBackFinished += 1 }   // KS1-B3: the cut
                    if !up {
                        if past { PhoneSwipeCut.lifted(finished: true, seconds: 0) }; if past { panes.sideMailboxes = true; panes.sideBackFinished += 1 } else { panes.sideBackCancelled += 1 }
                    }
                    dragX = 0
                }
            }
    }

    /// The hairline on the side pane's fold edge (the contract: the hairline is the side pane's), one hairline wide; the rest of the gap is room
    /// beside the fold on the frame's ground; with the band, nothing (the band is the gap). It draws last on the opening.
    private var hairline: some View {
        Rectangle().fill(gapStyle).frame(width: DuoPanesLayout.hairline).offset(x: DuoPanesLayout.hairline).accessibilityHidden(true)
            .opacity(hairlineShown ? 1 : 0)
            .animation(reduceMotion ? nil : DuoPanesMotion.hairline, value: hairlineShown)   // A2: the hairline draws last
    }

    private var hairlineShown: Bool { reduceMotion || (!entering && !closing) }

    /// Where the list stands: at the fold, blurred and cleared, while it arrives (A2) or leaves (A4); at rest otherwise, every effect exactly
    /// zero. Reduce Motion: always at rest.
    private var veil: DuoPanesVeil {
        if reduceMotion { return .rest }
        if closing { return .atTheFold }
        return entering ? .atTheFold : .rest
    }

    private func appeared() {
        panes.drawn = true; PhoneBodies.sideAppeared()   // unit S13.2: side_appeared
        panes.setSpace(space)
        panes.setApp(app)
        DuoPanesActs.keepAMailOpen(m)
        // A2: the arrangement turned two panes (the root inserts this pane only then): the list settles in one spring, nil under Reduce Motion.
        // The record of the movement (`motion`) is DuoPanesWatch's, from the frame's arrangement itself.
        withAnimation(DuoPanesMotion.animation(reduceMotion)) { entering = false }
    }
}

/// What the panes follow (DuoPanesActs.keepAMailOpen): the screen on top, the surface, the search and its first result, the open mail.
private struct DuoPanesFollow: ViewModifier {
    let m: AppModel

    private var firstResult: String? { SearchPhoneModel.shared.results.first?.row.messageId }
    private var firstPassage: ReaderPassage? {
        SearchPhoneModel.shared.results.first.flatMap { SearchPhoneFound.handOver($0, terms: SearchPhoneModel.shared.handOverTerms) }
    }
    private var openMail: String? { ThreadPhoneState.shared.target(m) }

    func body(content: Content) -> some View {
        content
            .onChange(of: m.overlay) { _, _ in follow() }
            .onChange(of: m.surface) { _, _ in follow() }
            .onChange(of: SearchPhoneModel.shared.active) { _, now in DuoPanesActs.searchChanged(m, active: now); follow() }
            .onChange(of: firstResult) { _, _ in follow() }
            // the same first mail with other words: its passage changes, and it is handed again (D7)
            .onChange(of: firstPassage) { _, _ in follow() }
            // a result or a row opened while a mail is already up changes the mail, not the screen on top: the kept mail and the preview follow it
            .onChange(of: openMail) { _, _ in follow() }
            // R7 (24 Nov; device s45: `fixture accounts all` brought 30 accounts' lines and no mail opened, two inboxes side by side): lines
            // arriving in the list (accounts added, a sync, a reset) run the rule M1 again, as the upright split does (DuoUprightView)
            .onChange(of: InboxPhoneState.shared.rows(m).count) { _, _ in follow() }
            // R8 (24 Nov; device s48): the open mail leaves the list shown (a tab, a mailbox, a filter): the event is its own availability
            .onChange(of: DuoPanesActs.mailGone(m)) { _, gone in if gone { follow() } }
            // round 5 (device b7f68be4f, the pose told: the empty reader stood beside 30 lines through the whole run): the right half empty
            // beside lines is M1's own event, whatever brought it (a reset with nothing open, the panes drawn after the screen settled)
            .onChange(of: DuoPanesActs.wantsAMail(m)) { _, want in if want { follow() } }
            // R5: the last account removed under an open mail: the mail goes at once (no timer: the engine's list arriving is the change)
            .onChange(of: DuoPanesActs.mailWithNoAccount(m), initial: true) { _, now in if now { DuoPanesActs.dropTheMail() } }
    }

    private func follow() { DuoPanesActs.keepAMailOpen(m) }
}
