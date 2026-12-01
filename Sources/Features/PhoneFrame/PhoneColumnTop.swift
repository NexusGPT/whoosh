import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// THE FIRST KEY'S TOP FOLLOWS THE SYSTEM'S OWN BLOCK (the lead's ruling K1.2 final, 24 Nov, on the hidden Duo's read of d23243a2c: the closed
/// screen's block [382, 0, 84, 174], an active occlusion region, while the first key stood at 161, 13 points inside it; the owner on his real
/// Duo, a timer running: "when dynamic island has minutes, it has some overlap of the button").
/// a. The column's block: the ACTIVE occlusion regions that reach the screen's edge at the column's side and are as wide as the column (within 1
///    point); its end is their lowest bottom. An inactive region is never used; the island's own small region lies inside the block.
/// b. The closed screen (the stack arrangement with the column): the first key's top IS the block's end, no gap of ours.
/// c. Every other arrangement that draws the column: the larger of its own block's end and the closed screen's top last read in this run; no
///    closed top read yet: the larger of its own end and the constant (the lead's text says "the constant"; the larger never stands a key in
///    the system's block, and equals the constant whenever the own end is above it: the opened read's 124).
/// d. No such region: DUO_COLUMN_KEYS_TOP_PT (161), `source` "constant"; else "system".
/// e. A change moves the keys at once in the same update: a block that GROWS moves them with no movement, so no frame stands a key in the
///    block (the case first-key-follows-a-change); a block that shrinks moves them up with the frame's swap movement (none under Reduce Motion).
///    The keys keep their sizes and gaps: the keys above the column's gap stand from the top, those under it from the bottom
///    (PhoneColumnStack), so the room between the wheel and the lower keys takes the difference.
/// f. Re-read without the app's content: PhoneBlockStrip, one plain UIView in the column's strip of the window, re-reads in its own layout and
///    when its margins follow the window's safe area. No timer, no display link, no notification of ours.
/// h. A test door (test copies only) hands a block's end as the system would, marked injected.
@MainActor @Observable
final class PhoneColumnTop {
    static let shared = PhoneColumnTop()
    /// The first key's top, in the column's own points from the screen's top (PhoneOwnColumn.topRoom takes it); the constant until a read.
    private(set) var top = PhoneMetrics.columnKeysTopClosed

    /// The closed screen's top as last read in this run (global points), the source last used per arrangement, the injected end.
    private(set) static var closedLast: Double?
    private(set) static var sources: [String: String] = [:]
    enum Injection: Equatable { case end(Double), noRegion }
    static var injection: Injection?

    /// a: the column's block's end among the regions read (global points), nil when none lies in the column's strip.
    nonisolated static func blockEnd(_ regions: [PhoneSystemBlock.Region], screen: CGRect, trailing: Bool?, width: CGFloat) -> Double? {
        guard let trailing, screen.width > 0 else { return nil }
        let inStrip = regions.filter { r in
            r.kind == "occlusion" && r.active && abs(r.frame.width - width) <= 1
                && (trailing ? abs(r.frame.maxX - screen.maxX) <= 1 : abs(r.frame.minX - screen.minX) <= 1)
        }
        return inStrip.map { Double($0.frame.maxY) }.max()
    }

    /// b, c, d: the top (global points) and its source for an arrangement, the block's end and the closed top last read.
    nonisolated static func rule(end: Double?, closed: Bool, closedLast: Double?) -> (top: Double, source: String) {
        let constant = Double(PhoneMetrics.columnKeysTopClosed)
        guard let end else { return (constant, "constant") }
        if closed { return (end, "system") }
        let floor = closedLast ?? constant
        return (max(end, floor), closedLast == nil && floor >= end ? "constant" : "system")
    }

    /// One reading decided: the end (the system's or the injected one), the top, its source; the closed top kept; the keys moved on a change.
    static func decide(_ r: inout PhoneSystemBlock.Reading) {
        let s = PhoneFrameState.shared, ctx = s.context
        let closed = ctx.arrangement == PhoneArrangementRule.stack
        var end = blockEnd(r.regions, screen: s.screen, trailing: ctx.columnEdge.map { $0 == .trailing }, width: PhoneMetrics.columnWidth)
        switch injection {
        case .end(let e) where closed: end = e; r.injected = true
        case .noRegion: end = nil; r.injected = true
        default: break
        }
        if closed, ctx.columnEdge != nil, let end { closedLast = end }
        let decided = rule(end: end, closed: closed, closedLast: closedLast)
        r.blockEnd = end ?? -1
        r.closedLast = closedLast ?? -1
        r.source = decided.source
        // the column's own points from the screen's top: its first key's global top is the screen's top plus this times the frame's scale
        let own = CGFloat(decided.top - Double(s.screen.minY)) / max(s.scale, 0.01)
        r.keysTop = Double(own)
        if ctx.columnEdge != nil { sources[ctx.arrangement] = decided.source }
        shared.move(to: own)
        #if os(iOS)
        if ctx.columnEdge != nil { askStrip() }   // K1.4 (c): never placed inside a read; on the main actor's next turn
        #endif
    }

    /// e: down at once; up with the swap movement (none under Reduce Motion). The transaction is marked so the column's stack, which lays a key
    /// set's change without animation, lets this one move.
    private func move(to new: CGFloat) {
        guard abs(new - top) > 0.01 else { return }
        let movement: Animation? = new > top || Self.reduceMotion ? nil : PhoneFrameMotion.swap
        var t = Transaction(animation: movement)
        t[PhoneColumnTopMove.self] = movement
        withTransaction(t) { top = new }
    }

    private static var reduceMotion: Bool {
        #if os(iOS)
        UIAccessibility.isReduceMotionEnabled
        #else
        false
        #endif
    }

    /// The strip view's box (global points), served on the row; empty with no strip.
    static var stripBox: [Double] {
        #if os(iOS)
        guard let v = strip else { return [] }
        return [Double(v.frame.minX), Double(v.frame.minY), Double(v.frame.width), Double(v.frame.height)]
        #else
        return []
        #endif
    }

    #if os(iOS)
    private static weak var strip: PhoneBlockStrip?
    /// f: the strip in the window at the column's side, as wide as the column, the window's height; it follows the window's bounds by its
    /// autoresizing (no reader of ours). Under the app's root view, no touch, nothing drawn.
    private static var stripAsked = false
    /// K1.4 (c): a read (and so the strip's own callbacks, which read) never adds or moves the strip in the same call: it asks for ONE placement
    /// on the main actor's next turn (no timer; several asks become one), which reads the window and the edge then.
    static func askStrip() {
        guard !stripAsked else { return }
        stripAsked = true
        Task { @MainActor in
            defer { stripAsked = false }
            if let edge = PhoneFrameState.shared.context.columnEdge, let window = PhoneWindowAnchor.window { keepStrip(in: window, trailing: edge == .trailing) }
        }
    }

    /// K1.4 (b): the strip is put in the window ONCE: nothing done when it already stands in that window at that place; the view is kept in
    /// `strip` BEFORE it is added, so a callback the adding raises finds it there (d9a126166: kept after, each callback added another).
    static func keepStrip(in window: UIWindow, trailing: Bool) {
        let w = PhoneMetrics.columnWidth
        let frame = CGRect(x: trailing ? window.bounds.maxX - w : window.bounds.minX, y: window.bounds.minY, width: w, height: window.bounds.height)
        let mask: UIView.AutoresizingMask = trailing ? [.flexibleLeftMargin, .flexibleHeight] : [.flexibleRightMargin, .flexibleHeight]
        if let s = strip, s.window === window, s.frame == frame, s.autoresizingMask == mask { return }
        if let old = strip, old.window !== window { strip = nil; old.removeFromSuperview() }
        let v: PhoneBlockStrip
        if let s = strip { v = s } else {
            v = PhoneBlockStrip()
            v.isUserInteractionEnabled = false; v.isAccessibilityElement = false; v.backgroundColor = .clear
            v.frame = frame; v.autoresizingMask = mask
            strip = v
            window.insertSubview(v, at: 0)
            PhoneSystemBlock.ask(.stripPlaced)   // K1.5 (a): once more after the strip's first layout (the next turn)
            return
        }
        if v.frame != frame { v.frame = frame }
        if v.autoresizingMask != mask { v.autoresizingMask = mask }
    }
    #endif

    /// h: TEST COPIES ONLY. `iphone-frame.test.block-end.<n>`: the closed screen's block ends at n (as the system would report it, marked
    /// injected); `.none`: the system reports no block anywhere; `.release`: the system's own again. Each re-reads at once.
    static func doors() -> [String: (AppModel) -> Bool] {
        guard PhoneSideStandIn.testCopy else { return [:] }
        var out: [String: (AppModel) -> Bool] = [:]
        for n in [150, 174, 190, 200, 220, 230, 240] {
            out["iphone-frame.test.block-end.\(n)"] = { _ in injection = .end(Double(n)); PhoneSystemBlock.pass(); return true }
        }
        out["iphone-frame.test.block-end.none"] = { _ in injection = .noRegion; PhoneSystemBlock.pass(); return true }
        out["iphone-frame.test.block-end.release"] = { _ in injection = nil; PhoneSystemBlock.pass(); return true }
        return out
    }
}

/// The movement of a top's move (PhoneColumnTop.move), carried in its transaction: the column's stack, which clears every animation of its
/// key set, puts this one back (nil: no movement, the block grew).
struct PhoneColumnTopMove: TransactionKey {
    static let defaultValue: Animation? = nil
}

#if os(iOS)
/// f: the plain view in the column's strip whose own layout re-reads the system's block, whatever the app's content does.
final class PhoneBlockStrip: UIView {
    override func layoutSubviews() { super.layoutSubviews(); PhoneSystemBlock.pass() }
    override func layoutMarginsDidChange() { super.layoutMarginsDidChange(); PhoneSystemBlock.pass() }
    override func didMoveToWindow() { super.didMoveToWindow(); if window != nil { setNeedsLayout(); setNeedsUpdateConstraints() } }
    /// K1.5 (b), the system's own signal (Apple, UIViewReservedRegion: "UIKit tracks the regions you read in updateConstraints() and runs it
    /// again when they change"): the strip reads its own regions here, both kinds with the inactive ones, then the pass (which reads the root
    /// view's, the same regions in the window's space), then super. UIKit calls this view's updateConstraints because it asks for
    /// constraint-based layout and marks itself on joining a window. K1.4 holds: the pass folds into a running one, and it adds or moves no
    /// view (decide only asks a placement for the main actor's next turn).
    override class var requiresConstraintBasedLayout: Bool { true }
    override func updateConstraints() {
        if #available(iOS 27.1, *) {
            _ = reservedRegions(kind: .occlusion, options: [.includeInactive])
            _ = reservedRegions(kind: .division, options: [.includeInactive])
        }
        PhoneSystemBlock.heard(.constraints)
        PhoneSystemBlock.pass()
        super.updateConstraints()
    }
}
#endif
