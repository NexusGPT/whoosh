import Foundation
#if os(iOS)
import UIKit
#endif

/// The foot bar's owner for the state row (the lead, film q13 of c3283f4c7: the order "keys held, card covers, keys change" read from the app's own
/// clock, never from a film's frame times). Plain statics, never a layout input and never observed:
/// - `foot_keys_of`: the screen whose keys the bar and the column hold (PhoneFrameKeys.footSurface); `foot_key_ids`: the foot's keys of that set;
/// - `cover_covers_foot`, `foot_handed`: the card's top at the foot's top now, and whether it has been there since the cover opened;
/// - `foot_trace`: TEST COPIES ONLY, each change of the owner `[surface, at_ms, cover_covers_foot then]`, at_ms from the last press (PhoneActClock), -1 with none.
@MainActor
enum PhoneFootTrace {
    private(set) static var changes: [(of: String, atMs: Double, covers: Bool)] = []
    /// TEST COPIES ONLY: the opening's moments since the cover opened, `[what, at_ms from the last press]`: "card-laid" (its first frame), "first-visible" (the first frame with progress),
    /// "content-drawn" (its content's first drawn frame), "keys-handed", "foot-hidden" / "foot-shown". Served as `cover_events`.
    private(set) static var events: [(what: String, atMs: Double)] = []
    private static var ms: Double { PhoneActClock.at.map { Date().timeIntervalSince($0) * 1000 } ?? -1 }

    static func event(_ what: String) {
        guard PhoneSideStandIn.testCopy else { return }
        events.append((what, ms))
        if events.count > 24 { events.removeFirst(events.count - 24) }
    }
    static func reset() { events = [] }
    /// An event once per opening (the cold delay's marks, the lead, q25: what of the frame's runs between the card's laying out and its first
    /// drawn frame): "host-change" (the cover's host took the route), "behind-held-laid" (the page under the cover laid out at its held height),
    /// "turn-ended" (the main thread's turn that laid the card out has ended), "display-tick" (the next display tick after the card was laid).
    static func once(_ what: String) {
        guard PhoneSideStandIn.testCopy, !events.contains(where: { $0.what == what }) else { return }
        event(what)
    }
    /// The card was laid: mark the end of this main-thread turn and the next display tick (test copies only, one tick, no layout).
    static func markTurnAndTick() {
        guard PhoneSideStandIn.testCopy else { return }
        DispatchQueue.main.async { PhoneFootTrace.once("turn-ended") }
        #if os(iOS)
        PhoneDisplayTick.next { PhoneFootTrace.once("display-tick") }
        #endif
    }

    static func note(_ of: String) {
        guard PhoneSideStandIn.testCopy else { return }
        changes.append((of, ms, PhoneFrameState.shared.coverCoversFoot))
        if changes.count > 24 { changes.removeFirst(changes.count - 24) }
    }

    static func fields(_ set: PhoneKeySet?, _ s: PhoneFrameState) -> ControlRow {
        ["foot_keys_of": PhoneFrameKeys.footSurface, "foot_key_ids": set?.foot.map(\.id) ?? [], "cover_covers_foot": s.coverCoversFoot,
         "foot_handed": s.footHanded, "foot_trace": changes.map { [$0.of, $0.atMs, $0.covers] as [Any] },
         "cover_content_drawn": s.coverContentDrawn, "cover_events": events.map { [$0.what, $0.atMs] as [Any] }, "swipe_events": PhoneSwipeTrace.rows]
    }
}

#if os(iOS)
/// One display tick, then gone (test copies only: the cold delay's "display-tick" mark).
@MainActor
final class PhoneDisplayTick: NSObject {
    private static var live: Set<PhoneDisplayTick> = []
    private var link: CADisplayLink?
    private var then: (@MainActor () -> Void)?

    static func next(_ then: @escaping @MainActor () -> Void) {
        let t = PhoneDisplayTick()
        t.then = then
        let link = CADisplayLink(target: t, selector: #selector(tick))
        t.link = link
        live.insert(t)
        link.add(to: .main, forMode: .common)
    }

    @objc private func tick() {
        link?.invalidate()
        link = nil
        then?()
        then = nil
        PhoneDisplayTick.live.remove(self)
    }
}
#endif
