import SwiftUI
#if os(iOS)
import UIKit
#endif

/// UNIT D1b, THE UPRIGHT DUO (iphone-duo-drag-r1 "Upright"; the owner, 29 Nov; the lead's rule of 16:1x: the hinge never changes the screen on
/// top): an open mail takes the whole space, its list rises OVER it from the bottom field (down, the fold, full), the mail laid out once under
/// it; with the list on top the list takes the space and no mail opens by itself. Read where the panes are laid, never in the root's pass.
@MainActor @Observable
final class DuoUprightRise {
    static let shared = DuoUprightRise()
    private init() {}

    enum Rest: String { case down, fold, full }
    /// The rest the person left, kept across mails and launches; the opening from the closed Duo puts it down (an open mail whole).
    nonisolated static let restKey = "whoosh.duo.uprightRest"
    nonisolated static func kept() -> String { UserDefaults.standard.string(forKey: restKey) ?? Rest.down.rawValue }

    private(set) var rest = Rest(rawValue: DuoUprightRise.kept()) ?? .down
    /// The list's seen height while the finger moves and the settle runs; nil at rest.
    private(set) var live: CGFloat?
    /// A finger on the grip, or its settle: the door's writes held (PhonePanes.holds), replayed once at the rest.
    private(set) var moving = false
    @ObservationIgnored private(set) var moves = 0
    @ObservationIgnored private(set) var settles = 0
    @ObservationIgnored private(set) var doorCalls = 0
    @ObservationIgnored private var anchor: CGFloat = 0
    @ObservationIgnored private var last: CGFloat = 0
    @ObservationIgnored private var finger = false
    @ObservationIgnored private var kept: [String: @MainActor () -> Void] = [:]   // the door writes held, the latest per key
    #if os(iOS)
    @ObservationIgnored private var tick: UIImpactFeedbackGenerator?
    #endif

    static var grip: CGFloat { CGFloat(WhooshConstants.DUO_RISE_GRIP_PT) }

    /// A mail on top: its list rises over it. Else the list itself is the screen on top and takes the whole space.
    var mailOnTop: Bool { Self.isMail(PhoneRouter.shared.nav.top) }
    nonisolated static func isMail(_ r: PhoneRoute?) -> Bool { if case .thread? = r { return true }; return false }
    private var space: CGSize { PhoneFrameState.shared.context.space }
    private var cut: (mail: CGFloat, gap: CGFloat) { DuoUprightView.cut(height: space.height, band: DuoFoldInputs.band(for: space)) }
    /// The bottom field's laid height (PhoneFramePaneFoot's bar: PhoneMetrics.paneBarHeight less what the arrangement's drop is less).
    var room: CGFloat { PhoneMetrics.paneBarHeight - (PhoneMetrics.duoFootDrop - PhoneMetrics.duoFootDrop(for: PhoneFrameState.shared.context)) }
    /// The room the mail leaves at the bottom: the field, and over an open mail the grip.
    var stackRoom: CGFloat { room + (mailOnTop ? Self.grip : 0) }
    /// The list's own laid height (the space above the field and the grip): it never changes while the list rises.
    var listHeight: CGFloat { max(0, space.height - room - Self.grip) }

    /// The list's seen height at a rest on a space `h` tall cut at `c` (else the drag's own): down none; the fold, its top at the cut; full, all.
    func height(_ r: Rest, in h: CGFloat? = nil, cut c: (mail: CGFloat, gap: CGFloat)? = nil) -> CGFloat {
        let h = h ?? space.height, c = c ?? cut, list = max(0, h - room - Self.grip)
        switch r {
        case .down: return 0
        case .fold: return min(list, max(0, h - c.mail - c.gap - room - Self.grip))
        case .full: return list
        }
    }
    /// Half folded (a fold band): no "full", nothing stands in the fold's band.
    var places: [Rest] { DuoFoldInputs.band(for: space) == nil ? [.down, .fold, .full] : [.down, .fold] }
    /// The list's seen height now.
    var seen: CGFloat { mailOnTop ? (live ?? height(rest)) : 0 }
    /// The side pane's height at the rest (DuoUprightSide.pane): the field, and over an open mail the grip and the list's seen height.
    func restSize(_ h: CGFloat, cut c: (mail: CGFloat, gap: CGFloat)) -> CGFloat { room + (mailOnTop ? Self.grip + height(rest, in: h, cut: c) : 0) }
    /// The side pane's height laid by PhoneSideStack: the live height while the finger moves, else the rest's.
    func size(_ restSize: CGFloat, _ arrangement: String?) -> CGFloat { arrangement == PhoneArrangementRule.uprightSplit && mailOnTop ? live.map { room + Self.grip + $0 } ?? restSize : restSize }
    /// The bottom field: the reply field with the list down; the search field (the inbox's) raised past DUO_RISE_FIELD_PT or with the list on top.
    var footSurface: String {
        guard mailOnTop, seen <= CGFloat(WhooshConstants.DUO_RISE_FIELD_PT) else { return SearchPhoneModel.shared.active ? "iphone-search" : InboxPhoneActs.surface }
        return ThreadPhoneKeys.surface
    }

    func begin() {
        guard !finger else { return }
        finger = true
        if !moving { live = height(rest); last = height(rest); moving = true; moves = 0; doorCalls = 0 }
        anchor = live ?? 0
        #if os(iOS)
        tick = DuoPanesMotion.systemReducesMotion ? nil : UIImpactFeedbackGenerator(style: .light)   // prepared once, never under Reduce Motion
        tick?.prepare()
        #endif
    }
    /// `dy`: the finger's travel down (up is negative): the list's top edge under the finger.
    func move(_ dy: CGFloat) {
        guard finger else { return }
        let ps = places.map { height($0) }   // height(_:in:cut:) has defaults: not a (Rest) -> CGFloat value
        let h = min(ps.max() ?? 0, max(0, anchor - dy))
        #if os(iOS)
        if DuoDragRule.crossed(last, h, places: ps) { tick?.impactOccurred() }   // one light tick at a rest place
        #endif
        last = h; moves &+= 1
        if live != h { live = h }
    }
    /// The finger left: the nearest rest place from where a flick would end (`velocity` down positive).
    func end(velocity: CGFloat) {
        guard finger else { return }
        finger = false
        settle(to: nearest(DuoDragRule.rest(at: last, velocity: -velocity, places: places.map { height($0) })))
    }
    /// Cancelled by the system, or the window lost (DuoRiseGrip): the hold ends at once on the nearest rest place, no settle.
    func lost() { if finger { drop() } }
    func drop() { guard moving else { return }; finger = false; rested(nearest(last)) }
    private func nearest(_ h: CGFloat) -> Rest { places.min { abs(height($0) - h) < abs(height($1) - h) } ?? .down }
    /// To a rest place in DUO_DRAG_SETTLE_MS, no bounce; Reduce Motion: a cut. The finger's end, a pick, the test door.
    func settle(to r: Rest) {
        let reduceMotion = DuoPanesMotion.systemReducesMotion
        if !moving { live = seen; last = seen; moving = true; moves = 0; doorCalls = 0 }
        if reduceMotion || !mailOnTop { live = height(r); rested(r); return }
        withAnimation(reduceMotion ? nil : DuoPaneDrag.settleCurve) { live = height(r) } completion: { DuoUprightRise.shared.settled(r) }
    }
    func settled(_ r: Rest) { if !finger, moving { rested(r) } }
    private func rested(_ r: Rest) {
        rest = r; UserDefaults.standard.set(r.rawValue, forKey: Self.restKey)
        moving = false; live = nil; settles &+= 1
        #if os(iOS)
        tick = nil
        #endif
        let replays = kept; kept = [:]
        for f in replays.values { f() }   // the held door writes, once, in this turn
    }
    /// The frame's door while the list moves (PhonePanes.holds): the write held, its latest form kept per key, counted.
    func hold(_ key: String?, _ replay: (@MainActor () -> Void)?) -> Bool { guard moving else { return false }; if let key, let replay { kept[key] = replay; doorCalls &+= 1 }; return true }

    /// The top became a mail: from the list on top the mail whole at once; from the raised list the list goes down in the settle (15:3x (a)).
    func picked(fromList: Bool) {
        if fromList { if rest != .down { rest = .down; UserDefaults.standard.set(Rest.down.rawValue, forKey: Self.restKey) }; return }
        if rest != .down || live != nil { settle(to: .down) }
    }
    /// Turning (15:3x): flat full -> down, half or narrow -> fold; down -> flat full, fold or full -> half. The hinge's opening: down (16:1x).
    func turned(from old: String?, to new: String?) {
        if new == PhoneArrangementRule.uprightSplit {
            let r: Rest = old == PhoneArrangementRule.twoPanes && !DuoPanesState.shared.listHidden ? .fold : .down
            rest = r; UserDefaults.standard.set(r.rawValue, forKey: Self.restKey)
        } else if new == PhoneArrangementRule.twoPanes, old == PhoneArrangementRule.uprightSplit {
            DuoPanesState.shared.listHidden = rest == .down
            DuoPaneDrag.shared.keyed(hidden: rest == .down)
        }
    }
    /// The fixture reset: down again, nothing kept.
    func reset() { rest = .down; UserDefaults.standard.removeObject(forKey: Self.restKey) }
    /// Served on `rows iphone-duo-upright.state` (DuoUprightProbe).
    var fields: [String: Any] {
        ["mail_on_top": mailOnTop, "rise": Double(seen), "rise_rest": mailOnTop ? rest.rawValue : Rest.full.rawValue, "rise_moving": moving,
         "rise_moves": moves, "rise_settles": settles, "rise_door_calls": doorCalls, "field_surface": footSurface, "rise_places": places.map(\.rawValue),
         "rise_list": PhoneRouter.shared.nav.searching && SearchPhoneModel.shared.active ? "results" : "list"]   // D1c: which list rose over the mail
    }
}

/// The upright list in its side pane (DuoUprightView): laid once at the space's height (no layout while it rises), its top at the list's edge,
/// opaque with a hairline, the grip over its top; no touch and no accessibility while none of it is seen; a pick from it sends it down.
struct DuoUprightList: ViewModifier {
    func body(content: Content) -> some View {
        let r = DuoUprightRise.shared
        let shown = r.mailOnTop && r.seen > 0
        return content
            .frame(height: r.listHeight, alignment: .top)
            .frame(maxHeight: .infinity, alignment: .top)
            .padding(.top, r.mailOnTop ? DuoUprightRise.grip : 0)
            .allowsHitTesting(shown)
            .accessibilityHidden(!shown)
            .background(alignment: .top) { if r.mailOnTop { DuoPanesMotion.ground.overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: DuoPanesLayout.hairline) } } }
            .overlay(alignment: .top) { if r.mailOnTop { DuoRiseGrip() } }
            .onChange(of: PhoneRouter.shared.nav.top) { old, new in if DuoUprightRise.isMail(new), old != new { r.picked(fromList: !DuoUprightRise.isMail(old)) } }
    }
}

/// The upright grip above the field (a 44 by 5 pill, DUO_RISE_GRIP_PT tall over the full width): the list's top under the finger; the tokens.
struct DuoRiseGrip: View {
    @GestureState private var down = false
    @Environment(\.scenePhase) private var phase

    var body: some View {
        Color.clear
            .frame(height: DuoUprightRise.grip)
            .frame(maxWidth: .infinity)
            .overlay {
                Capsule().fill(down ? WhooshPalette.label : WhooshPalette.separator)
                    .frame(width: DuoDragRule.pill.height, height: DuoDragRule.pill.width)
            }
            .contentShape(Rectangle())
            .gesture(drag)
            .onChange(of: down) { _, now in if !now { DuoUprightRise.shared.lost() } }   // a touch the system took away: the hold ends at once
            .onChange(of: phase) { _, now in if now != .active { DuoUprightRise.shared.drop() } }   // the window lost: the hold ends at once
            .onDisappear { DuoUprightRise.shared.drop() }
            .accessibilityHidden(true)   // the list stays reachable by the bottom field's search, and the mail's own Back
    }

    private var drag: some Gesture {
        DragGesture(minimumDistance: 0, coordinateSpace: .global)
            .updating($down) { _, s, _ in s = true }
            .onChanged { v in let r = DuoUprightRise.shared; r.begin(); r.move(v.translation.height) }
            .onEnded { v in DuoUprightRise.shared.end(velocity: v.velocity.height) }
    }
}
