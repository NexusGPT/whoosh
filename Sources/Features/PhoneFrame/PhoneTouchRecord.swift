import Foundation
import CoreGraphics
import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// UNIT K3.4 (the lead's order of 27 Nov 2026; the reading K3R.3: nothing served said "a touch reached the window and no key took it", so a
/// finger on a dead key left no trace): EVERY TOUCH IS SEEN. The window's one touch watch (SearchResultTouchWatch, SearchPhoneRows.swift: it
/// never recognises, cancels or delays a touch) is installed at the launch on the phone (PhoneFrame's appear and the scene's activation), and
/// tells this record each touch's end. Kept and served on `rows iphone-frame.state`: `touches`, `touch_last_x`, `touch_last_y` (window points),
/// `touch_last_ms` (ms since 1970), `touch_last_key` (the frame key pressed within 300 ms of the end, "" for none), `touch_missed`.
/// A touch that did not travel past the tap's slack and ended inside a drawn frame key's box, with no key pressed within 300 ms of its end,
/// writes ONE line to ui.log (PhoneActLog.keyMissed): `touch: missed key=<id> x=<pt> y=<pt> arr=<arrangement>`, ids and points only. A key
/// whose tap opens the system's menu (`menu`, PhoneKeyKinds) presses nothing by design and is never reported. One check per touch, 300 ms after
/// its end, on the main queue; nothing per frame.
/// UNIT F1.1-F1.4: an act the app took STAMPS (`acted()`: a time and a counter, nothing else): the four house button styles at the release, the
/// hand-made acts (tap gestures, the long press, the Toggles' changes, the Buttons of no house style, the band's given tap, a swipe's commit),
/// and one observer of the system's begin-editing notices for every text field. Each state block names itself while it is on (`open`, `shut`:
/// the block's own expression passes through unchanged). A tap with no stamp, no frame key's press and no router act within 300 ms of its end,
/// and no change of surface or overlay by the judge, is IDLE: one line `touch: idle x= y= surface= arr= by=<blocks on, or none>`. A missed
/// frame key is judged first and wins. What cannot stamp: a Menu's opening tap, a tap inside a focused text view or a web view, the system's
/// own sheets and menus, a tap that the screen answers only by scrolling. Served `touch_idle`, `touch_idle_x`, `touch_idle_y`, `touch_idle_by`,
/// `acts_stamped`, `blocks`, `block_oldest_ms`.
@MainActor
enum PhoneTouchRecord {
    static let pressWithin: TimeInterval = 0.3
    private(set) static var touches = 0
    private(set) static var lastX: Double = -1
    private(set) static var lastY: Double = -1
    private(set) static var lastMs: Double = -1
    private(set) static var lastKey = ""
    private(set) static var missed = 0
    private(set) static var graced = 0   // K3r1.3: touches not judged, each the one after a touch that ended in a menu key's box
    private static var afterMenu = false
    private static var lastEnd: Date?
    private(set) static var stamped = 0
    private(set) static var stampAt: Date?
    private(set) static var idle = 0
    private(set) static var idleX: Double = -1
    private(set) static var idleY: Double = -1
    private(set) static var idleBy = ""
    private static var on: [String: Date] = [:]
    /// The one observer of every text field's focus (a field's begin-editing is the act of a tap on it), made at the first touch's end.
    private static let focusWatch: [NSObjectProtocol] = {
        #if canImport(UIKit)
        return [UITextField.textDidBeginEditingNotification, UITextView.textDidBeginEditingNotification].map { name in
            NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { _ in MainActor.assumeIsolated { acted() } }
        }
        #else
        return []
        #endif
    }()

    /// The watch on the window, once (a later window, the scene's again, gets its own).
    static func install() { SearchResultTouch.install() }

    /// An act the app took: a time and a counter.
    static func acted() { stamped &+= 1; stampAt = Date() }

    /// A hit test's own value, passed through; the block `name` is on while it is false.
    static func open(_ name: String, _ takes: Bool) -> Bool { note(name, !takes); return takes }
    /// A disabled's own value, passed through; the block `name` is on while it is true.
    static func shut(_ name: String, _ off: Bool) -> Bool { note(name, off); return off }
    private static func note(_ name: String, _ blocking: Bool) {
        if blocking { if on[name] == nil { on[name] = Date() } } else if on[name] != nil { on[name] = nil }
    }
    /// The blocks on now, by name; the oldest one's age in ms (0 for none).
    static var blocks: [String] { on.keys.sorted() }
    static var blockOldestMs: Double { on.values.min().map { (Date().timeIntervalSince($0) * 1000).rounded() } ?? 0 }

    /// A touch ended at `p` (window points) after travelling `travel`; `cancelled`: the system took it (kept, never judged).
    static func ended(at p: CGPoint, travel: CGFloat, cancelled: Bool) {
        touches &+= 1; _ = focusWatch
        let end = Date()
        lastX = Double(p.x); lastY = Double(p.y); lastMs = end.timeIntervalSince1970 * 1000; lastKey = ""; lastEnd = end
        let surface = PhoneRouter.shared.nav.surfaceName, overlay = AppModel.shared.overlay
        // K3r1.3: the app cannot know a system menu stands open; the touch after one that ended on a menu key may only close it
        let grace = afterMenu; afterMenu = drawnKeys(at: p).contains { PhoneKeyKinds.kind($0) == "menu" }
        DispatchQueue.main.asyncAfter(deadline: .now() + pressWithin) {
            MainActor.assumeIsolated { judge(p, travel: travel, cancelled: cancelled, end: end, surface: surface, overlay: overlay, grace: grace) }
        }
    }

    /// 300 ms after the end, the key pressed around it is kept. J1.4, THE ORDER: the grace first (the touch after a touch that ended in a drawn
    /// menu key's box is judged by neither judge, J1.2); then the missed-key judge where a key is drawn now (a menu key's own tap is neither
    /// missed nor idle, J1.3); then the idle judge where no key is drawn now (J1.1). A missed key wins over idle.
    private static func judge(_ p: CGPoint, travel: CGFloat, cancelled: Bool, end: Date, surface: String, overlay: String?, grace: Bool) {
        let pressed = PhoneActClock.at.map { abs($0.timeIntervalSince(end)) <= pressWithin } ?? false
        if pressed, lastEnd == end { lastKey = PhoneActClock.lastId }
        if grace { graced &+= 1; return }   // K3r1.3, J1.2: not judged, no line
        let hits = drawnKeys(at: p)   // K3r1.2: a menu key's box among them: never counted, whatever key shares it
        if !hits.isEmpty {
            guard !pressed, !cancelled, travel <= SearchResultTouch.slack, let key = hits.first, !hits.contains(where: { PhoneKeyKinds.kind($0) == "menu" }) else { return }
            missed &+= 1
            PhoneActLog.keyMissed(id: key.id, x: p.x, y: p.y, arrangement: PhoneFrameState.shared.context.arrangement)
            return
        }
        idleJudge(p, travel: travel, cancelled: cancelled, pressed: pressed, end: end, surface: surface, overlay: overlay)   // F1.4
    }

    /// Unit F1.4: no frame key drawn now under the tap (J1.1; a missed key is judged above and wins), and nothing answered it within 300 ms.
    private static func idleJudge(_ p: CGPoint, travel: CGFloat, cancelled: Bool, pressed: Bool, end: Date, surface: String, overlay: String?) {
        func near(_ at: Date?) -> Bool { at.map { abs($0.timeIntervalSince(end)) <= pressWithin } ?? false }
        guard !pressed, !cancelled, travel <= SearchResultTouch.slack, drawnKeys(at: p).isEmpty else { return }
        guard !near(stampAt), !near(PhoneActLog.lastActAt), PhoneRouter.shared.nav.surfaceName == surface, AppModel.shared.overlay == overlay else { return }
        idle &+= 1; idleX = Double(p.x); idleY = Double(p.y); idleBy = blocks.isEmpty ? "none" : blocks.joined(separator: ",")
        #if os(iOS)
        PhoneActLog.touchIdleOnPhone(x: p.x, y: p.y, surface: surface, arrangement: PhoneFrameState.shared.context.arrangement, by: idleBy, page: PhoneIdlePage.word(surface: surface, overlay: overlay))
        #else
        PhoneActLog.touchIdle(x: p.x, y: p.y, surface: surface, arrangement: PhoneFrameState.shared.context.arrangement, by: idleBy)
        #endif
    }

    /// K3r1.1, K3r1.2: the keys drawn now whose box (this arrangement's) holds `p`. Never the kept boxes of all ids: a column place keeps its
    /// view when its key's id changes (PhoneKeyBox.swift:39), so the old id's box stays in `keyBoxes` (Mailboxes' tools.0 under the inbox's Filter).
    static func drawnKeys(at p: CGPoint) -> [PhoneKey] {
        return drawnNow().filter { key in PhoneKeyLive.drawn(key.id).contains { $0.contains(p) } }   // unit K1: the boxes of the frame now
    }

    /// The keys drawn now: the rule of the list `keys` the frame's row serves (PhoneFrameFeature.swift's `drawn`; FL218 holds the texts equal).
    static func drawnNow() -> [PhoneKey] {
        let s = PhoneFrameState.shared
        let ctx = s.context
        let set = PhoneFrameKeys.keys(for: PhoneFrameKeys.footSurface)
        let mode = set == nil ? "none" : (ctx.columnEdge != nil && ctx.columnPlace == .own ? "column" : "foot")
        return set.map { mode == "column" ? ($0.column.compactMap { $0 } + ($0.fieldKey.map { [$0] } ?? [])).filter { !s.columnOverflow.contains($0.id) } : ($0.findRaised || !$0.drawsFoot ? [] : $0.foot.filter { $0.slot != .field }) } ?? []
    }
}

/// UNIT K3.5: what a frame key's tap does, by its form (PhoneFrameKeyButton's three views and its long press): `menu` (the tap opens the
/// system's menu; no press follows), `wheel` (a slide on it also moves), `long` (a long press has a second act), else `press`. Whether a menu
/// stands open the code cannot know: SwiftUI's `Menu` gives no open state, so none is served.
@MainActor
enum PhoneKeyKinds {
    static func kind(_ key: PhoneKey) -> String {
        if !key.menu.isEmpty { return "menu" }
        if key.wheel != nil { return "wheel" }
        if key.longPress != nil { return "long" }
        return "press"
    }
}

/// UNIT K3.3: no hit shape of the frame under Apple's 44 x 44. The drawing stays; the shape grows into what stands beside it.
extension PhoneMetrics {
    static let hitLeast: CGFloat = 44
    /// The opened pane's reply field (28 tall): 8 above and below, into the card's own padding and the gap under its From line.
    static var paneFieldHitGrow: CGFloat { max(0, (hitLeast - cardFieldHeight) / 2) }
    /// The button field's microphone (22 wide): 10 toward the field, 12 toward the bar's end (its 8 padding, then 4: the phone's gap to More is 8,
    /// the closed Duo's row ends 4 past the capsule).
    static let micHitLead: CGFloat = 10
    static var micHitTrail: CGFloat { hitLeast - fieldMic - micHitLead }
    /// The field's second sign (22 wide): toward the field only, by enough that the microphone's lead (10, over the 6 gap) still leaves it 44.
    static var signHitLead: CGFloat { hitLeast - fieldMic + micHitLead - WhooshSpacing.s6 }
}

/// UNIT F1.6: a hit shape under 44 in `axis` grows to 44 there; the drawing and the layout stay (the padding is taken back after the shape).
extension View {
    func phoneHitLeast(_ axis: Edge.Set, drawn: CGFloat) -> some View {
        let grow = max(0, (PhoneMetrics.hitLeast - drawn) / 2)
        return padding(axis, grow).contentShape(Rectangle()).padding(axis, -grow)
    }
}
