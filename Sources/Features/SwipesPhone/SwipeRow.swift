import SwiftUI

/// The swipe row, ONE piece every part calls (inbox, quick start, Settings, Swipes): wrap a line in it, give it its ax id and what a commit
/// does. Four swipes (short and long, right and left), the act's word white on the solid selection blue under the shifted line, one haptic
/// on each threshold, the coach line for the first swipes, and every act a named accessibility action on the row (journeys rule 2).
/// The model changes on the release frame; nothing waits for an animation (docs/MOTION.md "Elastic card").
///
///     SwipeRow(id: "iphone-inbox.list.row.\(i)", acts: state.swipes, unread: r.unread, mail: r.messageId,
///              onCommit: { _, action in SwipeCommit.run(action, row: r, index: i, in: m) }) { PhoneRow(...) }
///
/// `content` must paint its own opaque ground (PhoneRow does): the strip sits behind it and never shows through.
/// UNIT L1.1 and L1.2: the line's gesture by the test copy's switch (PhoneRigLineSwipe): "pan" the system's pan (iOS; the Mac keeps the drag),
/// "old" today's simultaneous drag, "off" none.
private struct SwipeRowGesture<Drag: Gesture>: ViewModifier {
    let drag: Drag
    let pan: SwipeRowPanForm

    func body(content: Content) -> some View {
        #if os(iOS)
        switch PhoneRigLineSwipe.mode {
        case "old": content.simultaneousGesture(drag)   // L1.2: today's drag (the fault's control), the test copy only
        case "off": content
        case "pan": content.gesture(pan)   // L1.1, round 0: the system's pan, begun only sideways (the control of L1.5)
        case "pan-wait": content.gesture(pan.waiting())   // L1.6: round 0's attachment, the list's own pan waiting for this one to fail
        default: content.background(SwipeLineAnchor(pan: pan))   // L1.6 "pan-host", the default: the list's one pan finds this line at its question
        }
        #else
        content.simultaneousGesture(drag)
        #endif
    }
}

#if os(iOS)
typealias SwipeRowPanForm = SwipeRowPan
#else
typealias SwipeRowPanForm = Void   // the Mac build keeps the drag: no UIKit pan
#endif

struct SwipeRow<Content: View>: View {
    let id: String
    let acts: SwipeSettings
    var unread: Bool?
    var mail: String?
    /// `.live` on a mail line; Settings' Swipes sample passes `.sample` (the tint form, frame 64).
    var stripStyle: SwipeStripStyle = .live
    let onCommit: (SwipeSlot, SwipeAction) -> Void
    let content: Content

    @State private var dx: CGFloat = 0
    @State private var horizontal: Bool?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    private let peek = SwipePeek.shared
    private let snooze = SnoozeRequest.shared

    init(id: String, acts: SwipeSettings, unread: Bool? = nil, mail: String? = nil, stripStyle: SwipeStripStyle = .live,
         onCommit: @escaping (SwipeSlot, SwipeAction) -> Void, @ViewBuilder content: () -> Content) {
        self.id = id; self.acts = acts; self.unread = unread; self.mail = mail; self.stripStyle = stripStyle; self.onCommit = onCommit; self.content = content()
    }

    /// The first inbox's call (two swipes, no id): kept so a part not yet moved to the call above still compiles.
    init(leading: SwipeAction, trailing: SwipeAction, onCommit: @escaping (SwipeAction) -> Void, @ViewBuilder content: () -> Content) {
        var s = SwipeSettings.standard
        s.leading = leading
        s.trailing = trailing
        self.init(id: "", acts: s, onCommit: { _, action in onCommit(action) }, content: content)
    }

    /// A test door holds this row in a slot's pose; nil for every other row and for a real drag.
    private var held: CGFloat? {
        guard !id.isEmpty, peek.rowId == id, let slot = peek.slot else { return nil }
        return SwipeMetrics.offset(slot)
    }

    var body: some View {
        let _ = PhoneBodies.ran(.swipe)   // unit S9.5: this body's runs in the turn
        let shown = held ?? dx
        let zone = SwipeMetrics.zone(shown)
        ZStack {
            if shown != 0 { strip(shown, zone) }
            content
                .whooshAx(id.isEmpty ? "iphone-swipe-row.card" : id + ".card")
                .shadow(color: shown == 0 ? Color.clear : WhooshGlass.Lift.shadow.color(scheme), radius: SwipeMetrics.shadowRadius, x: shown > 0 ? -WhooshSpacing.s4 : WhooshSpacing.s4, y: 0)
                .offset(x: shown)
        }
        .clipped()
        .contentShape(Rectangle())
        .modifier(SwipeRowGesture(drag: drag, pan: panGesture))   // unit L1.1: the system's pan, begun only sideways (SwipeRowPan.swift)
        .sensoryFeedback(.impact(weight: .light), trigger: zone) { _, now in now == .short }
        .sensoryFeedback(.impact(weight: .medium), trigger: zone) { _, now in now == .long }
        .accessibilityActions {
            ForEach(SwipeSlot.allCases, id: \.self) { slot in
                Button(acts.action(slot).word(unread: unread)) { commit(slot) }
            }
        }
        .phoneSheet(isPresented: sheetOpen) { SnoozeSheetPhone() }     // the frame's guard (PhoneSheetGuard.swift): a late dismissal never wipes the next sheet
        .onDisappear { if let mail, snooze.mail == mail { snooze.close() } }
    }

    /// The Snooze sheet is open for this row's mail.
    private var sheetOpen: Binding<Bool> {
        Binding(get: { mail != nil && snooze.mail == mail }, set: { if !$0 { snooze.close() } })
    }

    /// One path for a swipe, a door and a named accessibility action: they do the same.
    private func commit(_ slot: SwipeSlot) {
        peek.committed(); PhoneTouchRecord.acted()
        SwipeTouchCounts.committed(slot.rawValue)   // unit G1.1: the record only (a plain store no view reads)
        onCommit(slot, acts.action(slot))
    }

    private var drag: some Gesture {
        DragGesture(minimumDistance: WhooshSpacing.s12, coordinateSpace: .global)
            .onChanged { v in
                if horizontal == nil {
                    let sideways = abs(v.translation.width) > abs(v.translation.height)
                    let fromEdge = v.startLocation.x < SwipeMetrics.edgeGuard && v.translation.width > 0
                    horizontal = sideways && !fromEdge
                    // unit G1.1: the decision as taken here, for the record only (a plain store no view reads; nothing above changes)
                    SwipeTouchCounts.began(id, decided: !sideways ? "vertical" : fromEdge ? "edge" : "sideways", start: v.startLocation, first: v.translation, at: v.time)
                }
                guard horizontal == true else { SwipeTouchCounts.changed(drawn: 0); return }
                dx = SwipeMetrics.follow(v.translation.width)   // 1:1 with the finger, no animation on the tracking path
                SwipeTouchCounts.changed(drawn: dx)
            }
            .onEnded { v in
                defer { horizontal = nil }
                guard horizontal == true else { SwipeTouchCounts.ended("rest", sideways: false, at: v.time); return }
                let zone = SwipeMetrics.released(dx: dx, predicted: v.predictedEndTranslation.width)
                SwipeTouchCounts.ended(zone == .rest ? "rest" : zone == .long ? "long" : "short", sideways: true, at: v.time)
                guard zone != .rest else { settle(); return }
                let slot = SwipeSlot.of(rightward: dx > 0, long: zone == .long)
                commit(slot)                                    // state first, on this frame
                if acts.action(slot).leavesAtOnce { dx = 0 } else { settle() }
            }
    }

    /// UNIT L1.1: the line's pan (iOS), begun only for a sideways move (SwipeRowPan's delegate decides and records the decision): from its first
    /// change the row follows the finger point for point, as the drag does; its release is the drag's (`release`); a pan taken away settles.
    #if os(iOS)
    private var panGesture: SwipeRowPan {
        SwipeRowPan(row: id, changed: { t in
            horizontal = true
            dx = SwipeMetrics.follow(t.width)   // 1:1 with the finger, no animation on the tracking path
            SwipeTouchCounts.changed(drawn: dx)
        }, ended: { predicted, time in
            defer { horizontal = nil }
            release(predicted: predicted.width, at: time)
        }, cancelled: { time in
            defer { horizontal = nil }
            SwipeTouchCounts.ended("rest", sideways: true, at: time)
            settle()
        })
    }
    #else
    private var panGesture: Void { () }
    #endif

    /// The release, the pan's (L1.1): the drag's own rule and acts (the zone, one commit path, the settle).
    private func release(predicted: CGFloat, at time: Date) {
        let zone = SwipeMetrics.released(dx: dx, predicted: predicted)
        SwipeTouchCounts.ended(zone == .rest ? "rest" : zone == .long ? "long" : "short", sideways: true, at: time)
        guard zone != .rest else { settle(); return }
        let slot = SwipeSlot.of(rightward: dx > 0, long: zone == .long)
        commit(slot)   // state first, on this frame (the one path the named actions call)
        if acts.action(slot).leavesAtOnce { dx = 0 } else { settle() }
    }

    private func settle() {
        withAnimation(reduceMotion ? nil : .spring(response: WhooshMotion.tabMorph, dampingFraction: WhooshMotion.tabMorphDamping)) { dx = 0 }
    }

    private func strip(_ shown: CGFloat, _ zone: SwipeZone) -> some View {
        let rightward = shown > 0
        let slot = SwipeSlot.of(rightward: rightward, long: zone == .long)
        let further = acts.action(SwipeSlot.of(rightward: rightward, long: true)).word(unread: unread)
        let coach = peek.coaching && zone == .short ? Words.text("Pull further for %@", further) : nil
        return SwipeStrip(action: acts.action(slot), unread: unread, rightward: rightward, armed: zone != .rest, coach: coach, style: stripStyle, visible: abs(shown))
    }
}
