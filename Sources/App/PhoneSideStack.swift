import SwiftUI

/// THE ONE STACK (the lead's decision, 21 Nov; the board's M1: "Closing it keeps the mail, at the line you were reading. A reply you started
/// follows you both ways"). The root draws ONE `PhoneStack` at ONE place in the tree in every arrangement: the phone, the Duo's two panes, the
/// fold's desk, the upright split. An arrangement of the new form gives only a SIDE PANE (PhoneSidePane): its edge, its size, the gap, its view,
/// and the slots of the stack's half. The two are laid by one Layout (PhoneSideLayout) whose subviews are always the side (or nothing) then the
/// stack, so a change of arrangement, or of axis (the upright split lays them on the vertical axis), moves the stack's frame and never its
/// identity: no stack is rebuilt, its pages, scroll places and focus stay.
struct PhoneSidePane {
    /// Where the side pane stands: .leading or .trailing (side by side), .top or .bottom (one above the other).
    let edge: Edge
    /// Its width (side by side) or height (one above the other); 0 hides it (Hide list) and the stack takes the whole space.
    let size: CGFloat
    /// The room between the side pane and the stack (the hairline is the side pane's, drawn on its own fold edge).
    var gap: CGFloat = 0
    /// UNIT D1b (the upright Duo): the side pane stands OVER the stack, which leaves only this much room at the bottom (the field and the grip).
    var over: CGFloat? = nil
    let view: AnyView
    /// How the side pane leaves when the arrangement goes (the Duo's closing: DuoPanesMotion.closing); the stack stays.
    var leaving: AnyTransition = .identity
    /// The stack's half: its pane word (PhonePanes, the undo capsule's half) and its ax id (the two panes: "mail", "iphone-duo.pane.mail").
    var stackPane: String? = nil
    var stackId: String? = nil
    /// Drawn under the stack's half (the reply card the panes draw under the mail).
    var stackFoot: AnyView? = nil
    /// Drawn above the stack's half (the upright split's top row of the open mail's keys, drawing O4 `upTop`).
    var stackHead: AnyView? = nil
    /// Drawn over both halves (the send wave crosses the fold).
    var overlay: AnyView? = nil
}

/// The side pane and the stack, laid on the side pane's axis: the side at its edge with its size, the gap, the stack in the rest. Always TWO
/// subviews in that order (the side, or a clear nothing), so the stack keeps its identity across every arrangement and axis.
struct PhoneSideLayout: Layout {
    let edge: Edge
    let size: CGFloat
    let gap: CGFloat
    /// THE CLOSED SCREEN IN THE OPENED HALF (the owner, 21 Nov 10:5x): the stack's box is at most this wide, against the far edge;
    /// what the half has more stays beside the fold, empty. Nil: the whole rest (the phone, the desk, the upright split), and the two panes with
    /// the list hidden by its key (the lead's ruling, 21 Nov, duopanes-hide: the mail takes the whole app; it returns to the closed screen's
    /// width when the list comes back).
    var stackMax: CGFloat? = nil
    /// UNIT D1a: the cap holds only while the stack's lead is at least this (the rest's half): under it the stack takes the room the list leaves.
    var capFrom: CGFloat = 0
    /// UNIT D1a, the `rest` form (DuoPaneDrag.Rewrap): the stack laid beside a side this wide while the finger moves; the side itself at `size`.
    var stackSide: CGFloat? = nil
    /// UNIT D1b: the side pane stands over the stack, which keeps the whole height less this room (PhoneSidePane.over).
    var over: CGFloat? = nil

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        proposal.replacingUnspecifiedDimensions()
    }

    /// The STACK is always the last subview (it is declared last); every subview before it stands in the side box: a side pane leaving by its
    /// transition beside its successor (three subviews for that time) is placed, never dropped (the lead's reading, 21 Nov). Nothing returns
    /// before a place.
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let side = max(0, size), room = side > 0 ? gap : 0
        let lead = max(0, stackSide ?? side), leadRoom = lead > 0 ? gap : 0   // D1a: the stack's own lead (the side's, or the rest form's start)
        var sideBox = bounds, stackBox = bounds
        switch edge {
        case .leading:
            sideBox.size.width = side; stackBox.origin.x = bounds.minX + lead + leadRoom; stackBox.size.width = max(0, bounds.width - lead - leadRoom)
        case .trailing:
            sideBox.origin.x = bounds.maxX - side; sideBox.size.width = side; stackBox.size.width = max(0, bounds.width - side - room)
        case .top:
            sideBox.size.height = side; stackBox.origin.y = bounds.minY + side + room; stackBox.size.height = max(0, bounds.height - side - room)
        case .bottom:
            sideBox.origin.y = bounds.maxY - side; sideBox.size.height = side; stackBox.size.height = max(0, bounds.height - (over ?? side + room))
        }
        if let cap = stackMax, lead >= capFrom - DuoDragRule.epsilon, edge == .leading || edge == .trailing, stackBox.width > cap {
            if edge == .leading { stackBox.origin.x = stackBox.maxX - cap }   // against the far (trailing) edge, the room beside the fold
            stackBox.size.width = cap
        }
        for (i, view) in subviews.enumerated() {
            let box = i == subviews.count - 1 ? stackBox : sideBox
            view.place(at: box.origin, anchor: .topLeading, proposal: ProposedViewSize(box.size))
        }
    }
}

/// The root's one-stack view: the chosen arrangement's side pane (none on the phone) and the ONE stack, the stack's half carrying the pane word,
/// the ax id, the foot and the box the arrangement names, an overlay over both. The arrangement's change moves the boxes in one spring of the
/// frame (PhoneFrameMotion.swap, MOTION_MAX_MS); the side pane leaves by its own `leaving`; Reduce Motion: the cut.
struct PhoneSideStack: View {
    let arrangement: String?
    let side: PhoneSidePane?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    /// THE OPENING (the lead's design, 21 Nov): when the arrangement changes to one with a side pane while the stack shows the list (its top
    /// changes with the opening: the closed screen showed the list, the opened one keeps a mail), the stack's half arrives from the fold, shifted
    /// toward it and clearing from a blur, in the frame's spring; when a mail was already open, the stack only moves to its half (no veil).
    @State private var veiled = false
    /// The stack's head row's own height (the upright split's top row, drawing O4 `upTop`), measured where it is drawn.
    @State private var headH: CGFloat = 0

    var body: some View {
        PhoneSideLayout(edge: side?.edge ?? .leading, size: DuoUprightRise.shared.size(DuoPaneDrag.shared.size(side?.size ?? 0, arrangement), arrangement), gap: DuoPaneDrag.shared.gap(side?.size ?? 0, side?.gap ?? 0, arrangement),
                        stackMax: arrangement == PhoneArrangementRule.twoPanes && (side?.size ?? 0) > 0 ? PhoneMetrics.duoClosedApp.width : nil,
                        capFrom: side?.size ?? 0, stackSide: DuoPaneDrag.shared.stackSide(side?.size ?? 0, arrangement), over: side?.over) {   // D1a: the drag's width, laid here only
            // the side pane takes the search's in-place back from ITS own edge (two panes: the search stands in the list's half); M1: over the stack while the line's act runs
            if let side { side.view.phoneInPlaceBack(ownBox: true).transition(.asymmetric(insertion: .identity, removal: side.leaving)).zIndex(DuoPanesLineOpen.shared.lifted ? 1 : 0) } else { Color.clear }
            PhoneStack()
                .offset(x: veiled ? veilShift.width : 0, y: veiled ? veilShift.height : 0).blur(radius: veiled ? PhoneMetrics.stackVeilBlur : 0)
                .opacity(veiled ? 0 : 1)
                .zIndex(side?.over == nil ? 0 : -1)   // D1b: upright, the list rises OVER the mail
                .scaleEffect(DuoPaneDrag.shared.stackScale(arrangement), anchor: .topTrailing)   // D1a, the rest form: drawn to the room the finger leaves
                .phoneStackHalf(side?.stackPane)
                // ON AN OPENING THE STACK DOES NOT MOVE (the lead, 21 Nov, film hinge-x3: the mail was drawn across the whole inner screen for the
                // system's first three frames): it stands in its half from the first frame, as the closed screen was (the system's kept picture);
                // only the side pane arrives or leaves in the frame's spring. A change of the list's size (Hide list) still moves it.
                .transaction(value: arrangement) { $0.animation = nil }
                // THE HEAD ROW RESERVES ITS HEIGHT (the lead, the real Duo turned upright, upright-u1 on 532d06a08: the open mail's title drawn over
                // the row's arrows and count, 4 under the half's top for 52 + 4): a top safe-area inset did not reach the page pushed inside the
                // system's stack. The stack is laid out under the row (a padding of the row's measured height); the row stands in that room
                .padding(.top, side?.stackHead == nil ? 0 : headH)
                .overlay(alignment: .top) {
                    if let head = side?.stackHead {
                        head.onGeometryChange(for: CGFloat.self) { $0.size.height } action: { headH = $0 }
                    }
                }
                .safeAreaInset(edge: .bottom, spacing: 0) { if let foot = side?.stackFoot { foot } }
                .accessibilityIdentifier(side?.stackId ?? "iphone-root.stack")
                .onGeometryChange(for: CGRect.self) { [hold = DuoPaneDrag.shared.stackHold] p in hold ?? p.frame(in: .global) } action: { PhoneFrameState.shared.setStackBox($0) }
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { _ = DuoPaneDrag.shared.held("stack", $0) }   // D1a: the box written at the rest
                .onAppear { PhoneFrameState.shared.stackBuilt() }   // the stack's identity: built once, never again across arrangements
        }
        .overlay { if let overlay = side?.overlay { overlay } }
        .overlay(alignment: .topLeading) { DuoPaneGrip(rest: side?.size ?? 0, arrangement: arrangement) }   // D1a: the grip over both panes
        // THE SEND WAVE OF THE STACK FORM (the lead's decision, 21 Nov: no phone screen started the wave on a real send): one trigger at the
        // root, alive across the page change, for the phone and the closed Duo: a reply's or a new message's send committed (a new outbox id)
        // fires the stage from the page's Send key; undo ends it; Reduce Motion: none. Not while the two panes are drawn (DuoPanesWave, blue).
        .sendWave(pane: PhoneSendWave.replyPane, origin: ReplyPhoneIds.send, on: arrangement == PhoneArrangementRule.twoPanes ? nil : QuickReplyModel.shared.outboxId)
        .sendWave(pane: PhoneSendWave.composerPane, origin: ComposerPhoneIds.send, on: arrangement == PhoneArrangementRule.twoPanes ? nil : ComposerModel.shared.outboxId)
        .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: arrangement)
        .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: side?.size)   // Hide list: the side pane's size, in the frame's spring
        .onChange(of: DuoPanesState.shared.resets) { _, _ in DuoPaneDrag.shared.reset(); DuoUprightRise.shared.reset() }   // D1a, D1b: the fixture reset keeps no rest
        .onChange(of: arrangement) { old, new in DuoUprightRise.shared.turned(from: old, to: new) }   // D1b: turning the Duo maps the rests
        .onChange(of: veiled) { _, now in PhoneFrameState.shared.setStackVeiled(now) }   // Job 2's read: a veil left on (served `stack_veiled`)
        .onChange(of: arrangement) { _, _ in
            let path = PhoneRouter.shared.nav.path
            guard side != nil, !reduceMotion, path.isEmpty || path.last == .inbox else { return }
            // RULING D2 (24 Nov): on the two panes the list IS the closed screen and keeps its half (PhonePanes.levelAbove gives Mailboxes the
            // left half): no veil, no push; it stands as an open mail stands (ruling D1: the closed content keeps its half)
            if arrangement == PhoneArrangementRule.twoPanes, path.last == .inbox, PhonePanes.levelAbove(PhoneRoute.inbox.surfaceName) != nil { return }
            // the panes' M1 rule pushes a mail into this stack in the same frames (DuoPanesActs.keepAMailOpen on the side pane's appear): that push
            // is set without the system's slide (PhoneStackPace.quietPush) so the only movement is the veil; the quiet ends with the veil's spring
            PhoneStackPace.shared.quietPush = true
            veiled = true                                              // the first frame at the fold, then the spring clears it: nothing waits
            DispatchQueue.main.async {
                withAnimation(PhoneFrameMotion.swap) { veiled = false } completion: { PhoneStackPace.shared.quietPush = false }
            }
        }
    }

    /// Toward the fold: the side pane's edge (the stack arrives from it).
    private var veilShift: CGSize {
        let d = PhoneMetrics.stackVeilShift
        switch side?.edge ?? .leading {
        case .leading: return CGSize(width: -d, height: 0)
        case .trailing: return CGSize(width: d, height: 0)
        case .top: return CGSize(width: 0, height: -d)
        case .bottom: return CGSize(width: 0, height: d)
        }
    }
}

/// The opening's veil of the stack's half: the ledger's DUO_PANE_SHIFT_PT and DUO_PANE_BLUR_PT (docs/CONSTANTS.md, the panes' same idea).
/// The stack form's wave panes (the stage's record, `rows mac-main.sendwave`).
enum PhoneSendWave {
    static let replyPane = "iphone-reply"
    static let composerPane = "iphone-composer"
}

extension PhoneMetrics {
    static let stackVeilShift = CGFloat(WhooshConstants.DUO_PANE_SHIFT_PT)
    static let stackVeilBlur = CGFloat(WhooshConstants.DUO_PANE_BLUR_PT)
}

extension View {
    /// The stack's half as a named pane (PhonePanes: its box, the undo capsule's half) when the arrangement names one; one structure either way.
    func phoneStackHalf(_ pane: String?) -> some View {
        environment(\.phonePane, pane)
            .overlay { if let pane { PhoneUndoHost(pane: pane) } }
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if let pane, !DuoPaneDrag.shared.held("pane:" + pane, $0) { PhonePanes.shared.set(pane, $0) } }
            .onChange(of: pane) { old, new in if let old, old != new { PhonePanes.shared.clear(old) } }   // the phone again: no pane left behind
            .onDisappear { if let pane { PhonePanes.shared.clear(pane) } }
    }
}
