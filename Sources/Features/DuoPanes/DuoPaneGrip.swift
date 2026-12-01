import SwiftUI

/// UNIT D1a: the grip on the line between the list and the mail (the lead's figures, "Handle": a 5 by 44 point pill on the line, the touch area
/// 28 points wide over the full height), and with the list gone the tab at the screen's left edge that brings it back under the finger. Drawn
/// by PhoneSideStack OVER both panes, a sibling of the list and of the stack: the list's scroll, the lines' swipes and the pane's edge swipe to
/// Mailboxes never see its touches, and it never sees theirs. Its colours are the app's tokens: the separator's at rest, the label's while held.
struct DuoPaneGrip: View {
    /// The arrangement's rest for the side pane (the half, or 0 with the list hidden).
    let rest: CGFloat
    let arrangement: String?
    /// The finger's liveness, the system's own: false on a lift AND on a cancel (which never calls `onEnded`).
    @GestureState private var down = false
    @Environment(\.scenePhase) private var phase

    var body: some View {
        let d = DuoPaneDrag.shared
        if d.on(arrangement) {
            let w = d.live ?? d.size(rest, arrangement)
            Color.clear
                .frame(width: DuoDragRule.grip)
                .frame(maxHeight: .infinity)
                .overlay {
                    Capsule().fill(down ? WhooshPalette.label : WhooshPalette.separator)
                        .frame(width: DuoDragRule.pill.width, height: DuoDragRule.pill.height)
                }
                .contentShape(Rectangle())
                .offset(x: max(0, w - DuoDragRule.gripHalf))   // on the line; with the list gone, the tab at the left edge
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { DuoPaneDrag.shared.gripBox = $0 }
                .gesture(drag)
                .onChange(of: down) { _, now in if !now { DuoPaneDrag.shared.lost() } }   // a touch the system took away: the hold ends at once
                .onChange(of: phase) { _, now in if now != .active { DuoPaneDrag.shared.drop() } }   // the window lost: the hold ends at once
                .onDisappear { DuoPaneDrag.shared.drop() }
                .accessibilityHidden(true)   // the column's Hide list key is the accessible way (Show list with the list gone)
        }
    }

    /// The list's edge under the finger, 1 to 1, from the first point; the end on the nearest rest place counted from where a flick would end.
    private var drag: some Gesture {
        DragGesture(minimumDistance: 0, coordinateSpace: .global)
            .updating($down) { _, s, _ in s = true }
            .onChanged { v in let d = DuoPaneDrag.shared; d.begin(); d.move(v.translation.width) }
            .onEnded { v in DuoPaneDrag.shared.end(velocity: v.velocity.width) }
    }
}

/// The frame's foot in the stack's half follows the drag (PhoneFrame's footLead reads the stack's box, which is held while the finger moves):
/// a leaf, so only it runs per frame.
struct DuoFootLead: ViewModifier {
    func body(content: Content) -> some View { content.padding(.leading, DuoPaneDrag.shared.footShift) }
}

/// The mail's content at most DuoDragRule.column wide, centred in its half, on the page's own opaque ground (the lead's grant (a)): on the two
/// panes only; the web mail's fit (WideMailFit) then measures the column, not the half. One structure always: no page is rebuilt.
struct DuoMailColumn: ViewModifier {
    let route: PhoneRoute
    func body(content: Content) -> some View {
        let two = PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes
        return content.frame(maxWidth: route.isThread && two ? DuoDragRule.column : .infinity).frame(maxWidth: .infinity)
            .background { if route.isThread { PhoneFrameGrounds.ground(for: ThreadPhoneState.overlayId).color.ignoresSafeArea(.container, edges: .all) } }
    }
}
