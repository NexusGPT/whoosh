import SwiftUI

/// A key's arrival from PHONE_KEY_ARRIVE_SCALE to 1, in the push's time, when it comes with a change of the keys' owner. THE REST SIZE IS NOT
/// A STATE (the lead, dev-77ab7d081: a key held its 0.9 at rest on two screens, through a state that was to become 1): the scale is a keyframe
/// animator's value, whose value at rest is its initial one, 1. An arrival is one finite run from the small scale to 1; a new arrival restarts
/// it, and no interruption leaves it anywhere but 1. The trigger counts arrivals; nothing here holds a size.
@MainActor
struct PhoneKeyArrival: ViewModifier {
    /// The keys' owner the last arrival saw, and when it changed (the first key to come after a change notes it; none at the app's start).
    static var owner = ""
    static var changedAt = Date.distantPast
    let id: String
    /// The column's keys fade in with their run (their set changes without animation, so no insertion fades them); the foot's keep their fade.
    var fades = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var arrivals = 0     // the animator's trigger: how many arrivals this copy ran, never a size
    @State private var copy = UUID()   // this copy, for the served trace (PhoneKeyArrivalTrace)
    @Environment(\.phoneColumnWords) private var words   // which of the column's two forms this copy is in (the trace only)

    func body(content: Content) -> some View {
        let _ = PhoneKeyArrivalTrace.seen(id, copy, runs: arrivals, words: words)
        content
            .keyframeAnimator(initialValue: 1.0, trigger: arrivals) { view, scale in
                view.scaleEffect(CGFloat(scale))
                    .opacity(fades ? (scale - Double(PhoneMetrics.keyArriveScale)) / (1 - Double(PhoneMetrics.keyArriveScale)) : 1)
            } keyframes: { _ in
                MoveKeyframe(Double(PhoneMetrics.keyArriveScale))
                SpringKeyframe(1.0, duration: PhoneFrameMotion.pushSeconds, spring: .smooth)
            }
            // the copy's own drawn box, every scale on it included, for the trace (a copy drawn after its going shows by this box)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneKeyArrivalTrace.framed(copy, $0) }
            .onDisappear { PhoneKeyArrivalTrace.gone(copy) }
            .onAppear {
                let top = PhoneFrameKeys.footSurface, now = Date()
                if PhoneKeyArrival.owner != top { if !PhoneKeyArrival.owner.isEmpty { PhoneKeyArrival.changedAt = now }; PhoneKeyArrival.owner = top }
                let pushing = now.timeIntervalSince(PhoneKeyArrival.changedAt) < PhoneFrameMotion.pushSeconds && !reduceMotion && !PhoneSendCut.now && !PhoneSwipeCut.now && DuoLineOpenStack.keysFade == nil   // M2: the cross-fade alone
                if pushing { arrivals += 1 }
                PhoneKeyArrivalTrace.appeared(id, copy, runs: arrivals)
            }
    }
}

extension View {
    /// A key of one screen only: see PhoneKeyArrival.
    func phoneKeyArrives(_ id: String, fades: Bool = false) -> some View { modifier(PhoneKeyArrival(id: id, fades: fades)) }
}
