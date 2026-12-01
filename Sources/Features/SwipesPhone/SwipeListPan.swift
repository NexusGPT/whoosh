#if os(iOS)
import SwiftUI
import UIKit

/// UNIT L1.5 "pan-host" (the lead, round 2 of unit L1; s263 on 676709bd6: the line's pan refused a quick flick rightly and the list still got it
/// too late): ONE pan recogniser for the whole list, added to the list's own scroll view from UIKit's side. The list's pan waits for it to fail;
/// it asks, once at its question, which line lies under the finger's start (the visible lines' anchor views, walked at the question only) and
/// begins only for a sideways move on a line (the edge's rightward start left to the back). The line it found takes the changes and the release
/// through its own callbacks (SwipeRowPan's, the same acts). Nothing is written while the list scrolls: an anchor appearing finds the scroll
/// view and adds the pan only if none is there.
struct SwipeLineAnchor: UIViewRepresentable {
    let pan: SwipeRowPan

    func makeUIView(context: Context) -> SwipeLineAnchorView {
        let v = SwipeLineAnchorView()
        v.isUserInteractionEnabled = false   // the anchor takes no touch: the list's one pan does
        v.line = pan
        return v
    }

    func updateUIView(_ v: SwipeLineAnchorView, context: Context) { v.line = pan }
}

/// The line's anchor: its box is the line's (the row's background), its `line` the line's callbacks and id.
final class SwipeLineAnchorView: UIView {
    var line: SwipeRowPan?

    override func didMoveToWindow() {
        super.didMoveToWindow()
        if window != nil { SwipeListPan.shared.install(from: self) }
    }
}

@MainActor
final class SwipeListPan: NSObject, UIGestureRecognizerDelegate {
    static let shared = SwipeListPan()
    /// The line the running pan moves (found at the question).
    private weak var active: SwipeLineAnchorView?

    /// The nearest scroll view above the anchor gets the one pan, once.
    func install(from anchor: UIView) {
        var up = anchor.superview
        while let v = up, !(v is UIScrollView) { up = v.superview }
        guard let scroll = up as? UIScrollView else { return }
        if (scroll.gestureRecognizers ?? []).contains(where: { $0.delegate === self }) { return }
        let pan = UIPanGestureRecognizer(target: self, action: #selector(moved(_:)))
        pan.maximumNumberOfTouches = 1
        pan.delegate = self
        scroll.addGestureRecognizer(pan)
    }

    @objc private func moved(_ pan: UIPanGestureRecognizer) {
        guard let line = active?.line else { return }
        let t = pan.translation(in: nil)
        switch pan.state {
        case .began, .changed:
            line.changed(CGSize(width: t.x, height: t.y))
        case .ended:
            let v = pan.velocity(in: nil)
            line.ended(CGSize(width: t.x + SwipeRowPan.carried(v.x), height: t.y + SwipeRowPan.carried(v.y)), Date())
            active = nil
        case .cancelled, .failed:
            line.cancelled(Date())
            active = nil
        default:
            break
        }
    }

    /// The question, once per touch: the line under the start, and a sideways move on it.
    func gestureRecognizerShouldBegin(_ g: UIGestureRecognizer) -> Bool {
        guard let pan = g as? UIPanGestureRecognizer, let scroll = pan.view else { return false }
        let t = pan.translation(in: nil), here = pan.location(in: nil)
        let start = CGPoint(x: here.x - t.x, y: here.y - t.y)
        guard let anchor = Self.anchors(in: scroll).first(where: { $0.convert($0.bounds, to: nil).contains(start) }), let line = anchor.line else { return false }
        let sideways = abs(t.x) > abs(t.y)
        let fromEdge = start.x < SwipeMetrics.edgeGuard && t.x > 0
        let begins = sideways && !fromEdge
        SwipeTouchCounts.began(line.row, decided: !sideways ? "vertical" : fromEdge ? "edge" : "sideways", start: start, first: CGSize(width: t.x, height: t.y), at: Date())
        if !begins { SwipeTouchCounts.ended("rest", sideways: false, at: Date()) }
        active = begins ? anchor : nil
        return begins
    }

    /// The list's own pan waits for this one to fail: a vertical start fails it at once at the question; once it has begun, the list's pan
    /// fails (one touch, one mover).
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
        other === (g.view as? UIScrollView)?.panGestureRecognizer
    }

    /// The visible lines' anchors under the scroll view, walked at the question only.
    private static func anchors(in v: UIView) -> [SwipeLineAnchorView] {
        v.subviews.flatMap { s in (s as? SwipeLineAnchorView).map { [$0] } ?? anchors(in: s) }
    }
}
#endif
