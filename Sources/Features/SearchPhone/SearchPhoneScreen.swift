import SwiftUI

/// The iPhone search screen (layout D, look S1, inside the inbox's frame): paper ground, the results where the inbox rows were, and a glass
/// foot docked over the keyboard (cards, offers, the one field), then the save sheet over all of it. The text is searched as it is typed; nothing waits
/// on the network (the engine reads the local index, the meaning model runs on the phone).
///
/// The inbox's search pill presents it: `InboxPhoneScreen` mounts this view in place of its list while the pill is open
/// (docs/lanes/searchphone.md "Hand-over"). On its own it is the surface `iphone-search`.
public struct SearchPhoneScreen: View {
    var onClose: () -> Void = {}
    private let model = SearchPhoneModel.shared
    /// The page's box before the field's clip (global), so the clip never feeds back into what it measures.
    private var frameState: PhoneFrameState { PhoneFrameState.shared }

    /// The list ends at the frame's typing field, never under it: with the keyboard up the field stands above the keyboard and the list is cut at the field's top, so
    /// nothing of the list shows in the gap between the field and the keyboard (closed Duo, picture dev-9a7fc0349). Read from the frame's served boxes, no number typed.
    /// N1.13 (unit N1 round 5): the frame's lengths as TAKEN after the pass (BelowFactsTaker's `.task(id:)`, on the half point grid, as G5 does for the foot), never
    /// the boxes the frame's foot is writing in this pass; the keys are the set last handed (SearchPhoneKeys.set: stored, no build here).
    @State private var below = BelowFacts()
    @Environment(\.phoneFrame) private var frame   // unit E1.1 on the search: the Duo's top air (0 on the plain phone)

    private func belowField(pageBottom: CGFloat) -> CGFloat {
        let f = below.field, frameState = below
        guard frameState.keyboardHeight > 0, f.height > 0, pageBottom > 0 else { return 0 }
        // On a Duo the list ends at the frame's bar line: the keyboard's top less what the frame puts over the list's lower end (`PhoneFramePaneFoot.cover`: the raised bar,
        // its offers line when offers stand, and the 8 above the keyboard), a value from the frame's own metrics, never a number of this part. The plain phone keeps the field's top.
        if frameState.paneRule, let keys = SearchPhoneKeys.set() {
            let line = frameState.keyboardTop - PhoneFramePaneFoot.cover(keys) * frameState.scale
            return max(0, (pageBottom - line) / max(frameState.scale, 0.01))
        }
        // Q2.4: the phone's list ends at the top of the foot's first drawn part: the frame's offers' line stands over the field when offers stand
        return max(0, (pageBottom - (f.minY - SearchPhoneSteady.offersRoom(scale: frameState.scale))) / max(frameState.scale, 0.01))
    }

    #if os(iOS)
    public init(onClose: @escaping () -> Void = {}) { self.onClose = onClose; PhoneActLog.made() }   // unit P1.2: made=
    #else
    public init(onClose: @escaping () -> Void = {}) { self.onClose = onClose }
    #endif
    /// B2.1, B2.2 (unit B2): drawn UNDER a page pushed over it (InboxPhoneScreen, one pane): it only stands. No touch and no accessibility reach it;
    /// its keys, its field and the keyboard are the frame's, which follow the top page, never this screen; its appear's `open()` writes no word
    /// while the router's top is not the inbox (SearchPhoneModel.open, N1.3).
    var covered = false
    init(covered: Bool) { self.covered = covered }

    public var body: some View {
        let _ = PhoneBodies.ran(.search)   // unit R2.2: this body's runs in the turn
        let _ = PhoneActLog.mark(.searchBody)   // T6.1
        ZStack(alignment: .bottom) {
            // the foot (cards, chips, offers, the field) is the list's bottom inset, not a layer over it: the lines end above the foot and none shows
            // through a card or the field (integration 12, pictures command, move-list, open), and the foot rides above the keyboard
            // the inset hangs off a plain container, never off the scroll view itself: a scroll view keeps its own keyboard handling and carried the foot
            // under the keys whenever its results were short (integration 19 and 20: `offers`, `pill`); the composer's foot is built this way and rides the keys
            // the page's bottom comes from the reader's own proxy into the padding: no state, no measured frame fed back
            GeometryReader { g in
                VStack(spacing: 0) { SearchPhoneResults(model: model) }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    SearchPhoneBar(model: model, app: AppModel.shared)
                        .background { PhoneGround.list.phoneFootEdge().ignoresSafeArea(.container, edges: .bottom) }   // E2.3: the foot's edge
                }
                // the frame's raised field floats over the page's bottom (the Duo's foot rides above the keyboard): the list AND the chips and cards of the bar end at its
                // top, so no line, chip or card stands under it (S1, S2, N2 of the testers' walks)
                .padding(.bottom, belowField(pageBottom: g.frame(in: .global).maxY))
                // unit E1.1 (the owner): the first line's ink stands DUO_TOP_AIR_PT under the Duo's top: the air less the line's own room (the idle list's section word, else the count line). After the foot's inset: searchphone-check pins the container's first lines
                .padding(.top, max(0, PhoneHead.topAir(frame) - (model.phase == .idle ? WhooshSpacing.s6 : SearchPhoneMetrics.countBlock - PhoneType.footnote.lineHeight)))
            }
            if model.naming { SearchPhoneSaveSheet(model: model).transition(.opacity) }
        }
        // the ground reaches the screen's edges but never the keyboard's region: a child that ignores the keyboard area makes the stack as tall as the
        // screen, and the foot then sits under the keys (picture states offers and pill, integration 12)
        .background { PhoneGround.list.ignoresSafeArea(.container).whooshAx("iphone-search.ground") }
        // the whole screen, keyboard region included: the one reference the case measures the field against (the ground above stops at the keyboard)
        .background { Color.clear.ignoresSafeArea().whooshAx("iphone-search.screen") }   // the frame the case reads: the whole screen, keyboard region included
        .onAppear { model.open() }
        .onChange(of: model.active) { _, now in if !now { onClose() } }
        .background { BelowFactsTaker(below: $below) }   // unit S9.1: the copy (N1.13) taken by a leaf; this body reads only `below`
        .onAppear { SearchPhoneDrawn.drawn += 1 }   // B2.5 (unit B2): how many copies of the results are drawn now
        .allowsHitTesting(PhoneTouchRecord.open("search-covered", !covered)).accessibilityHidden(covered)   // B2.2: covered, it only stands
        .onChange(of: covered, initial: true) { _, now in SearchPhoneDrawn.covered = now }   // B2.5
        .onDisappear { SearchPhoneDrawn.drawn -= 1 }
    }
}

/// B2.5 (unit B2): the search's results as drawn, for the socket only (`results_drawn`, `results_covered` on `rows iphone-search.state`): how many
/// copies of this screen stand now (1 at most is right), and whether the one drawn stands under a page pushed over it. Never observed.
@MainActor
enum SearchPhoneDrawn {
    static var drawn = 0
    static var covered = false
}

/// N1.13 (unit N1 round 5): the frame's facts the search's list end reads (SearchPhoneScreen.belowField), each length on the half point grid; the names
/// are the frame's own (PhoneFrameState), so `belowField` reads the same words.
struct BelowFacts: Equatable {
    var field: CGRect = .zero
    var keyboardHeight: CGFloat = 0
    var keyboardTop: CGFloat = 0
    var scale: CGFloat = 1
    /// The Duo's rule (two panes, or the closed Duo's column up): the list ends at the frame's bar line.
    var paneRule = false

    @MainActor static func now() -> BelowFacts {
        let s = PhoneFrameState.shared
        let half = { (v: CGFloat) in (v * 2).rounded() / 2 }
        return BelowFacts(field: CGRect(x: half(s.findField.minX), y: half(s.findField.minY), width: half(s.findField.width), height: half(s.findField.height)),
                          keyboardHeight: half(s.keyboardHeight), keyboardTop: half(s.keyboardTop), scale: s.scale,
                          paneRule: s.context.arrangement == PhoneArrangementRule.twoPanes || SearchPhoneKeys.columnUp)
    }
}

/// Unit S9.1 (a measured value is read in a leaf, never in a screen's body): the leaf of no size that takes the search's copy of the frame's
/// facts. Only this body reads them (BelowFacts.now()); its `.task(id:)` writes the screen's `below` after the pass in which a length moved by
/// half a point, as the screen's own task did (N1.13): the same copy at the same moment.
struct BelowFactsTaker: View {
    @Binding var below: BelowFacts

    var body: some View {
        Color.clear.frame(width: 0, height: 0)
            .task(id: BelowFacts.now()) { below = BelowFacts.now() }
    }
}
