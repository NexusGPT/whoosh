import Foundation

/// The missing half of the stack's drop rule (lead's ruling, 20 Nov 16:1x). PhoneStackPace.systemSet drops a system write named stale or behind
/// (inside the settle time it cannot tell the system's stale copy from a person's early swipe back). When the system had ALREADY moved its own
/// screen, the drop left the phone showing one screen under another screen's word and keys. So after any drop, once the settle time has passed
/// since the last hand, the page the stack SHOWS (the last stack mark that appeared and is not gone) is compared with the router's top (the top
/// of the path last handed). Different: the router's path is handed again ONCE (the resync the stack's body reads). Still different one settle
/// time later: no second hand, a `reconcile-fault` line in the stack's record and a count in its row, for the checks to read.
/// Unlike merge 21's `resyncOnDrop` (a hand at the very drop, while the system's own pop was still running: trial22c, the system popped the
/// re-drawn page again in the same millisecond, contacts red in 2 of 4), this one waits until the system has stopped moving and hands at most once.
@MainActor
final class PhoneStackReconcile {
    static let shared = PhoneStackReconcile()
    /// Past the settle time, so the system's own move has ended (seconds).
    static let margin = 0.05

    /// The stack's marks that appeared and are not gone, oldest first: the last one is the page the stack shows (none: its root, Mailboxes).
    private(set) var visible: [String] = []
    /// Each page's drawn copies that appeared and are not gone (the lead, s09: thread #5 drawn twice, one copy's disappear took the page out
    /// of `visible` while it stood on the screen). A page leaves `visible` only when its last drawn copy is gone.
    private var copies: [String: Set<UUID>] = [:]
    private(set) var hands = 0
    private(set) var faults = 0
    private var armed = false

    // MARK: N1.6 the net (unit N1 round 3)

    /// THE NET AFTER EVERY HAND: at rest, the page on top of the handed path is on the screen. Armed by each hand whose top changes
    /// (PhoneStackPace.hand); one settle time later, and once the system's transition (if one still runs) has ended, the shown top is compared with
    /// the handed one. Different: ONE net hand (PhoneStackPace.netHand, the top under a new token, `net-hand`, counted in `hands`); still different
    /// one settle time after it: `net-fault`, counted in `faults`. A healthy push waits for nothing: the check runs after it and changes nothing.
    /// A newer hand replaces a pending check (one check per top). `stack net off|on` (test copies, Verbs.swift) turns it off and on; on by default.
    var netOn = true
    private var netGen = 0
    /// The top key the net itself handed: its own hand never arms a new check (the pending second look judges it).
    private var netKey: String?

    /// N1.10 (unit N1 round 4): the net's FIRST look, seconds after the hand (the 500 ms look stays as the second).
    static let earlyLook = 0.1
    /// The check whose early look handed: its 500 ms look is then the second look (a fault if the page is still absent, never a second hand).
    private var earlyGen = -1

    func netArm(_ pace: PhoneStackPace, grows: Bool = false) {
        guard netOn else { return }
        if let k = netKey, pace.handedTopKey == k { return }
        netKey = nil
        netGen &+= 1
        let gen = netGen
        if grows {
            let depth = Self.navDepth()
            DispatchQueue.main.asyncAfter(deadline: .now() + Self.earlyLook) { [self] in netEarly(pace, gen: gen, depthAtHand: depth) }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + Double(PhoneStackPace.settleMs) / 1000 + Self.margin) { [self] in netCheck(pace, gen: gen, second: false) }
    }

    /// The system's controllers now (PhoneBackSwipe's served depth); -1 where it is not served (the Mac).
    private static func navDepth() -> Int {
        #if os(iOS)
        return PhoneBackCounts.live()["back_depth"] as? Int ?? -1
        #else
        return -1
        #endif
    }

    /// N1.10 THE EARLY LOOK, for a hand that GROWS the path (a push): it hands at once only when ALL hold: the top is not on the screen; no transition
    /// runs; the system's depth did not grow since the hand; the stack has built some page since the hand but NOT the top. A healthy push can never
    /// meet the last two together on any machine: the system's depth grows when the push is given to it, and the stack builds every page of a path in
    /// the one pass that reads it (the list's record: `hand; built inbox; built thread`). A stack that has not yet run its pass (a slow machine, a long
    /// main thread) has built nothing since the hand, so the early look does nothing and the 500 ms look judges, as before.
    private func netEarly(_ pace: PhoneStackPace, gen: Int, depthAtHand: Int) {
        guard gen == netGen, netOn, visible.last != pace.handedTopKey else { return }
        #if os(iOS)
        guard PhoneBackSwipe.shared.coordinator == nil, Self.navDepth() <= depthAtHand else { return }
        #endif
        guard let top = pace.handedTop, !pace.builtSinceHand.isEmpty, !pace.builtSinceHand.contains(top.token) else { return }
        hands &+= 1
        earlyGen = gen
        netKey = pace.netHand("net-hand-early")
    }

    private func netCheck(_ pace: PhoneStackPace, gen: Int, second firstSecond: Bool) {
        guard gen == netGen, netOn else { return }   // a newer hand took over, or the net was turned off
        let second = firstSecond || earlyGen == gen   // N1.10: after an early hand this look is the second
        #if os(iOS)
        // still moving: look again when the system's own transition ends (no wait on a healthy push: it ended long before)
        // the record says it waited (`net-waits`): a transition that never ends leaves that line with no `net-hand` after it
        if let c = PhoneBackSwipe.shared.coordinator,
           c.animate(alongsideTransition: nil, completion: { _ in DispatchQueue.main.async { MainActor.assumeIsolated { self.netCheck(pace, gen: gen, second: second) } } }) { pace.noteReconcile("net-waits"); return }
        #endif
        if visible.last == pace.handedTopKey {
            if second { pace.noteReconcile("net-drawn") }
            return
        }
        if second {
            faults &+= 1
            pace.noteReconcile("net-fault")
            return
        }
        hands &+= 1
        netKey = pace.netHand()
        DispatchQueue.main.asyncAfter(deadline: .now() + Double(PhoneStackPace.settleMs) / 1000 + Self.margin) { [self] in netCheck(pace, gen: gen, second: true) }
    }

    static func key(_ id: String, _ token: Int) -> String { "\(id)#\(token)" }

    func appeared(_ id: String, token: Int, copy: UUID) {
        let k = Self.key(id, token)
        copies[k, default: []].insert(copy)
        visible.removeAll { $0 == k }
        visible.append(k)
    }

    func gone(_ id: String, token: Int, copy: UUID) {
        let k = Self.key(id, token)
        guard copies[k]?.remove(copy) != nil else { return }   // a copy that never appeared takes nothing away
        if copies[k]?.isEmpty == true { copies[k] = nil; visible.removeAll { $0 == k } }
    }

    /// A system write was dropped: one comparison when the settle time since the last hand has passed (one per drop; drops meanwhile join it).
    func dropped(_ pace: PhoneStackPace, sinceHandMs: Double) {
        guard !armed else { return }
        armed = true
        let wait = max(0, Double(PhoneStackPace.settleMs) - sinceHandMs) / 1000 + Self.margin
        DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [self] in check(pace, second: false) }
    }

    private func check(_ pace: PhoneStackPace, second: Bool) {
        if visible.last == pace.handedTopKey {
            armed = false
            pace.noteReconcile(second ? "reconcile-drawn" : "reconcile-same")
            return
        }
        if second {
            faults &+= 1
            armed = false
            pace.noteReconcile("reconcile-fault")
            return
        }
        hands &+= 1
        pace.rehand()
        DispatchQueue.main.asyncAfter(deadline: .now() + Double(PhoneStackPace.settleMs) / 1000 + Self.margin) { [self] in check(pace, second: true) }
    }
}
