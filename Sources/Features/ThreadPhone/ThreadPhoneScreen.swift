import SwiftUI

/// The open mail (screen 23, layout D, look S1): the top line (All inboxes, "1 of 23", the arrows), the subject with its label and
/// "Why here?", the earlier messages as one line each, the open message on the paper. The foot bar (Done, the field, More) is the frame's
/// (ThreadPhoneKeys), never drawn here. Loading, empty and error each have a state: the mail draws from the local store at once, a body not
/// on the phone says "Not downloaded yet", a mail the core no longer lists shows the empty state with its Back.
public struct ThreadPhoneScreen: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// The open mail's scroll (local-ui): a reply card brought into view goes to the content's bottom EDGE, as the Mac's quick reply does
    /// (ReaderPane.swift:102, `position.scrollTo(edge: .bottom)`), which the ScrollView resolves against the content it has when it applies it.
    @State var position = ScrollPosition(edge: .top)
    /// THIS page's scroll view box: the room reads it, never the shared record every page of the stack wrote (local42: a lifted page's box,
    /// -393 to 437, put the room at the 8 pt gap, so the sending, sent and kept-draft cards rested under the bar).
    @State var viewBox: CGRect = .zero
    /// THIS page's boxes and scroll place, by reference (no redraw): the found word's move, the row's scroll and the card's keeping read them;
    /// the shared records take them only while this page is on the screen (ThreadPageBox.shown).
    @State var page = ThreadPageBox()
    /// Unit S2.1: this page's stage for the mail it shows (ThreadPhoneStages.swift): 0 the subject, 1 the summary, the folds and the open
    /// message's head, 2 its body, its files and the cards. A test copy's one-pass switch draws all at once.
    @State var stage = ThreadOpenStage.onePass ? 2 : 0
    /// Unit S6.1: the mail the stage is for: a new mail on this same page draws its stage 0 until its own stages begin (stageShown).
    @State var stageFor = ""
    @Environment(\.colorScheme) private var scheme
    @Environment(\.phoneFrame) var frame
    /// The stack's word that this page is its top (root's PhoneStackDestination): the page's `shown` reads it (r5 round 2).
    @Environment(\.phoneOnTop) private var onTop
    let m = AppModel.shared
    private let state = ThreadPhoneState.shared

    #if os(iOS)
    public init() { PhoneActLog.made() }   // unit P1.2: made=
    #else
    public init() {}
    #endif


    public var body: some View {
        let _ = PhoneBodies.ran(.thread)   // unit R2.2: this body's runs in the turn
        let thread = state.thread(m)
        ZStack(alignment: .bottom) {
            PhoneGround.list.ignoresSafeArea()
            VStack(spacing: 0) {
                if !frameDrawsTop { ThreadTopLine(state: state) }
                if let thread { conversation(thread) } else { unavailable }
            }
            // No fade of its own: the frame draws the one ground over the foot (PhoneFootGround, root/frame PhoneFrameBars.swift), over this page.
            VStack(spacing: WhooshSpacing.s12) {
                if let words = state.failure {
                    ThreadFailureLine(words: words) { state.clearFailure() }
                        .frame(maxWidth: .infinity).transition(.opacity)
                }
            }
        }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: state.failure)
        // the frame's sheet guard (root/frame 5d9556592, PhoneSheetGuard.swift): a leaving sheet's late nil never clears the sheet asked after it
        .phoneSheet(item: sheetBinding) { s in ThreadSheetHost(sheet: s).onAppear { shownHere = s } }
        .onAppear { state.begin(m) }
        .background { ThreadCoverWatch { Color.clear.onChange(of: ThreadCardFocus.coverMoves) { _, moves in if !moves { revealCards() } } } }   // R2.3: read by a leaf
        .onChange(of: onTop, initial: true) { _, top in page.onTop = top }
        .onChange(of: thread?.messageId, initial: true) { _, id in ThreadDrawn.shownMessage = id ?? ""; ThreadDrawn.shownSubject = thread?.subject ?? "" }
        .onChange(of: thread?.messageId, initial: true) { _, _ in openStages() }   // unit S2.1: each mail the page shows starts at stage 0
        .onChange(of: scheme, initial: true) { _, s in ThreadDrawn.scheme = s == .dark ? "dark" : "light" }
        .onChange(of: frameDrawsTop, initial: true) { _, _ in ThreadDrawn.subjectSize = subjectStyle.size }
        .onChange(of: besideReply, initial: true) { _, b in ThreadDrawn.form = b ? "beside-reply" : "whole" }
        .environment(\.threadPageBox, page)
        .accessibilityIdentifier("iphone-thread")
    }

    private func conversation(_ thread: ReaderThread) -> some View {
        let stage = stageShown(thread.messageId)   // unit S6.1: the ONE read of the stage, 0 for a mail its stages are not yet for
        return ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                let _ = PhoneBodies.ran(.convo)   // unit R2.2: this body's runs in the turn
                ThreadSubject(thread: thread, label: state.row(m)?.labelNames.first, top: subjectTop, style: subjectStyle) { state.sheet = .why }
                // unit S2.2: stage 1, under the subject (the tap's pass draws the subject alone)
                if stage >= 1 {
                // `.sumc` under the title (drawing 23: subj, summary, fold): the Mac reader's own summary store (ReaderSummary.swift)
                ThreadSummaryCard(threadId: thread.threadId)
                // Every earlier message as its row, on the phone and in either pane of the opened Duo (beside a reply too): a tap opens it in
                // place and scrolls it into view; a tap on an open one folds it back; several may be open.
                if thread.earlierCount > 0 {
                    ThreadAnswerReader { answered in ThreadFoldStrips(thread: thread, expanded: state.expanded, answered: answered) { i in   // R2.3: read by a leaf
                        withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { state.toggleExpanded(i) }
                    } }
                }
                ThreadOpenMessage(thread: thread, state: state, stage: stage)
                Color.clear.frame(height: 0).id("stage1-" + thread.messageId).onAppear { stageDrew(1, thread.messageId) }   // unit S6.3: stage 1 drawn
                }
                // unit S2.2: stage 2, under the open message: the cards' slot
                if stage >= 2 {
                // The reply's cards (screens 37 to 39): the sends of this thread and its kept draft (the reply part's). A new or changed
                // card scrolls the mail so the card shows above the foot bar (round 3).
                // int12: the refused card's three keys are wider than the card (the reply part's row), and the open mail took that width:
                // no margins, the top line cut at both edges. The slot takes the width it is given, whatever its content asks.
                ThreadCardsSlot(thread: thread) { revealCards() }
                    .frame(minWidth: 0, maxWidth: .infinity, alignment: .leading)
                Color.clear.frame(height: 0).id("stage2-" + thread.messageId).onAppear { stageDrew(2, thread.messageId) }   // unit S6.3: stage 2 drawn
                }
                Color.clear.frame(height: 0).id(ThreadCardFocus.cardsEnd)
                // The room under the cards is the frame's foot bar's height plus the gap (ThreadCardFocus.room): a scroll to the bottom edge puts the
                // cards' end the gap above the bar, in every arrangement whose foot the frame reports (PhoneFrameState.ground).
                ThreadCardsRoom(viewBox: $viewBox).id(ThreadCardFocus.anchor)   // unit S9.2: the room reads the boxes, this page does not
            }
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in page.content = box; page.onScreen { ThreadCardFrames.shared.content = box } }
        }
        .scrollPosition($position)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in page.view = box; page.onScreen { ThreadDrawn.viewport = box } }
        // one page stack across the Duo's opening and closing (root/frame 2967083e0): the view keeps its own place; this only reports it
        .onScrollGeometryChange(for: CGFloat.self) { $0.contentOffset.y + $0.contentInsets.top } action: { _, y in
            page.scrollY = y
            page.onScreen { if abs(y - ThreadDrawn.scrollY) >= 1 { ThreadDrawn.scrollY = y } }
        }
        .onScrollGeometryChange(for: CGFloat.self) { $0.contentInsets.top } action: { _, t in page.onScreen { ThreadDrawn.insetTop = t } }
        .onScrollGeometryChange(for: PageBottom.self) { PageBottom($0) } action: { old, new in followGrowth(old, new) }
        .onScrollPhaseChange { _, phase in if phase == .interacting { ThreadCardFrames.shared.revealed = false; ThreadFound.heldByPerson = true } }
        // local27: the socket's tap on a row (ThreadPhoneFeature) changes `expanded` without the view's tap closure: the row's scroll follows
        // the state, whoever opened it
        // the test copy's door (ThreadPhoneFeature `iphone-thread.test.scroll.<n>`): the page to a given place, by the same position
        .onChange(of: state.scrollAsk) { _, ask in
            guard let ask, page.shown else { return }      // the ask is the shown page's: a page off the screen neither moves nor takes it
            if ask < 0 { position.scrollTo(edge: .bottom) } else { position.scrollTo(y: ask) }
            state.scrollAsk = nil
        }
        .onChange(of: state.expanded) { old, new in
            ThreadCardFrames.shared.revealed = false
            if let i = new.subtracting(old).first { withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { scrollToRow(i) } }
        }
        .scrollIndicators(.hidden)
        .phoneDuoTopBand(ThreadPhoneKeys.surface, ground: PhoneGround.list)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
        .task(id: thread.threadId) { await ReaderSummaryStore.shared.load(m, threadId: thread.threadId) }
        .refreshable { _ = state.reload(m) }
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in
            viewBox = box
            if box.minY >= 0 { ThreadCardFrames.shared.view = box }   // the socket's record: a page on the screen, never one lifted above it
        }
        .accessibilityIdentifier("iphone-thread.list")
    }

    /// ONE scroll per card change, once the card has its size (ThreadCardFrames.pending, cleared here): to the content's bottom edge, where the
    /// room under the cards is the foot bar's height plus the gap (ThreadCardFocus.room), so the card's end stands the gap above the bar. The
    /// motion follows the change (docs/MOTION.md): nothing waits on it, and Reduce Motion jumps.
    /// The sheet this page instance presented. Every open pushes a new page (iphone-root.page.iphone-thread#N), and all of them bind the ONE
    /// shared `state.sheet`: the leaving page's sheet, finishing its dismissal, wrote nil through its own binding after the new page had asked
    /// More (local18 Duo dark, note-typed: "iphone-thread.more.note did nothing", the click refused because `sheet` was no longer `.more`).
    /// A nil from a sheet that is not the one asked now is dropped (counted for the socket); a swipe down on the sheet on screen still clears.
    @State private var shownHere: ThreadSheet?
    private var sheetBinding: Binding<ThreadSheet?> {
        Binding(get: { state.sheet }, set: { new in
            if new == nil, let asked = state.sheet, asked != shownHere { ThreadDrawn.sheetNilDropped += 1; return }
            state.sheet = new
        })
    }

    private func revealCards() {
        let f = ThreadCardFrames.shared
        f.takeBack(page)      // r5 round 2: the page on screen's own cards' box, dropped while its box did not count as shown
        if !f.pending, f.revealed, !f.revealing { keepNewestCard(); return }
        // The scroll waits for the reply's cover to settle (local15: no foot drawn meanwhile). In the send's cut (root's PhoneSendCut, 1.5 s from
        // a Send) the page stands at the card at once, unanimated, behind the wave (wave-w9); every other scroll keeps its movement.
        if PhoneSendCut.now, f.pending, f.cards.height > 0 {
            f.pending = false
            f.scrolls += 1
            f.revealed = true
            f.lastReveal = (animated: false, cut: true)
            var t = Transaction()
            t.disablesAnimations = true
            withTransaction(t) { position.scrollTo(edge: .bottom) }
            return
        }
        guard f.pending, f.cards.height > 0, !ThreadCardFocus.coverMoves else { return }
        DispatchQueue.main.async {      // after this layout pass: the card's rows have their size and the room its height
            guard f.pending else { return }
            f.pending = false
            f.scrolls += 1
            f.revealed = true
            f.lastReveal = (animated: !reduceMotion, cut: false)
            f.revealing = true
            withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { position.scrollTo(edge: .bottom) } completion: { f.revealing = false; keepNewestCard() }
        }
    }

    private var unavailable: some View {
        PhoneEmpty(symbol: "envelope", title: ThreadPhoneWords.unavailableTitle, line: ThreadPhoneWords.unavailableLine)
            .frame(maxHeight: .infinity, alignment: .top)
            .accessibilityIdentifier("iphone-thread.unavailable")
    }
}

/// Unit S9.2: the room under the cards as its own view: only its body reads this page's view box and, through ThreadCardFocus.room, the
/// frame's foot boxes, so their writes run this leaf, never the page's conversation. The same height as the page's own spacer had.
struct ThreadCardsRoom: View {
    @Binding var viewBox: CGRect
    var body: some View { Color.clear.frame(height: ThreadCardFocus.room(view: viewBox)) }
}
