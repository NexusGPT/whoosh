#if os(iOS)
import SwiftUI
import UIKit

/// UNIT L1.1 (the lead, 26 Nov; the owner; s256, s260, s262 on 5cdeec4af: eighteen vertical
/// drags that started on a line moved the list 0 points, the line's simultaneous drag having taken each one): the line's swipe is the
/// system's own pan. Its delegate lets it BEGIN only for a sideways move (more sideways than up or down at its start; a rightward start
/// within the edge guard is left to the back), so every other touch is refused before the pan begins and the list's scroll takes it
/// untouched. What the swipe does is SwipeRow's (the callbacks below); the decision is recorded in SwipeTouchCounts (unit G1's record).
/// iOS only: the Mac build keeps SwipeRow's drag.
struct SwipeRowPan: UIGestureRecognizerRepresentable {
    /// The row's ax id, for the record only.
    let row: String
    /// Each change from the pan's beginning: the translation in the window's points (the global space).
    let changed: @MainActor (CGSize) -> Void
    /// The release: the translation where a scroll view's deceleration would carry it (SwiftUI's predicted end), and the time.
    let ended: @MainActor (CGSize, Date) -> Void
    /// The pan taken away (a second finger, the system, the app leaving).
    let cancelled: @MainActor (Date) -> Void
    /// L1.6 "pan-wait": the list's own pan (a scroll view's) waits for this pan to fail; false for round 0's form ("pan").
    var waitsForMe = false

    /// This pan with the list's own pan made to wait for it (the "pan-wait" form).
    func waiting() -> SwipeRowPan { var p = self; p.waitsForMe = true; return p }

    /// A scroll view's own pan (the list's), the one recogniser the line's pan orders itself with.
    @MainActor static func isScrollPan(_ g: UIGestureRecognizer) -> Bool { (g.view as? UIScrollView)?.panGestureRecognizer === g }

    func makeCoordinator(converter: CoordinateSpaceConverter) -> Coordinator { Coordinator(row: row) }

    func makeUIGestureRecognizer(context: Context) -> UIPanGestureRecognizer {
        let pan = UIPanGestureRecognizer()
        pan.maximumNumberOfTouches = 1
        pan.delegate = context.coordinator
        context.coordinator.waits = waitsForMe
        return pan
    }

    func updateUIGestureRecognizer(_ pan: UIPanGestureRecognizer, context: Context) { context.coordinator.waits = waitsForMe }

    func handleUIGestureRecognizerAction(_ pan: UIPanGestureRecognizer, context: Context) {
        let t = pan.translation(in: nil)
        switch pan.state {
        case .began, .changed:
            changed(CGSize(width: t.x, height: t.y))
        case .ended:
            let v = pan.velocity(in: nil)
            ended(CGSize(width: t.x + Self.carried(v.x), height: t.y + Self.carried(v.y)), Date())
        case .cancelled, .failed:
            cancelled(Date())
        default:
            break
        }
    }

    /// How far a release at this speed (points per second) carries on, as a scroll view decelerates at the normal rate: the predicted end
    /// SwiftUI's drag gave the same release rule (SwipeMetrics.released).
    static func carried(_ speed: CGFloat) -> CGFloat {
        let rate = UIScrollView.DecelerationRate.normal.rawValue
        return speed / 1000 * rate / (1 - rate)
    }

    @MainActor
    final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        let row: String
        /// L1.6 "pan-wait": the list's own pan waits for this pan to fail (`waitsForMe`).
        var waits = false
        init(row: String) { self.row = row }

        /// L1.6 "pan-wait": the list's own pan (the other) must wait for this pan to fail; this pan fails at once at its question for any
        /// vertical start, and once it has begun the list's pan fails (one touch, one mover). Round 0's form answers false (UIKit's default).
        func gestureRecognizer(_ g: UIGestureRecognizer, shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
            waitsForMe && Self.isScrollPan(other)
        }
        private var waitsForMe: Bool { waits }
        private static func isScrollPan(_ g: UIGestureRecognizer) -> Bool { SwipeRowPan.isScrollPan(g) }

        /// L1.1: asked once, when the pan would begin (the finger has moved past the system's slop): a sideways move begins the line's swipe;
        /// a vertical one, or a rightward start within the edge guard, is refused here and left to the list's scroll or the back.
        func gestureRecognizerShouldBegin(_ g: UIGestureRecognizer) -> Bool {
            guard let pan = g as? UIPanGestureRecognizer else { return false }
            let t = pan.translation(in: nil), here = pan.location(in: nil)
            let start = CGPoint(x: here.x - t.x, y: here.y - t.y)
            let sideways = abs(t.x) > abs(t.y)
            let fromEdge = start.x < SwipeMetrics.edgeGuard && t.x > 0
            let begins = sideways && !fromEdge
            SwipeTouchCounts.began(row, decided: !sideways ? "vertical" : fromEdge ? "edge" : "sideways", start: start, first: CGSize(width: t.x, height: t.y), at: Date())
            if !begins { SwipeTouchCounts.ended("rest", sideways: false, at: Date()) }   // refused: no change and no end follow
            return begins
        }
    }
}
#endif
