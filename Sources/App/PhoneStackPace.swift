import Foundation
import CoreGraphics
import Observation

/// The path the phone's one NavigationStack is GIVEN (root round 16h; pacing and guard removed in round 16n).
///
/// The stack draws `shown`, which `follow` sets from `.onChange` AFTER the render pass in which the router changed (PhoneRootStack.swift), never the
/// router's path read live inside that pass. With that alone, 20 runs of two pushes with no wait drew every page (lead's trial, 19 Nov, a483e4653);
/// the wait that once delayed a push (up to 450 ms, against the owner's words) and the guard against a stale write-back of the
/// system (never seen in any run) are gone. A write of the system that repeats the path it was given is no move. Every other write is taken and
/// logged with its path (`rows iphone-root.stack`), so a run shows what the system wrote if a blank page comes back.
@MainActor @Observable
final class PhoneStackPace {
    static let shared = PhoneStackPace()

    /// What the stack shows; nil until the first path is given (the stack then draws the router's path itself, so the first frame is already right).
    private(set) var shown: [PhoneStackItem]?
    /// The path the NavigationStack was last HANDED (its binding's `get`). Root round 16s: the stack can write back exactly that path after `shown`
    /// moved ahead and before it drew the new one; that is an echo of what it was given, not a person's Back (round 19: a smart folder's line moved
    /// the router to the inbox, the stack echoed Mailboxes, the echo was taken as a Back and the router popped).
    @ObservationIgnored private var handed: [PhoneStackItem]?
    /// Root round 16u (kind 2 of trial A/B): the path handed BEFORE the last one, and whether the new top screen has appeared since. A write of that
    /// older path before the appearance is the system's stale copy (trial B: the old guard kept the move; trial A: taken as a Back, the word fell back to
    /// Mailboxes). No time window: the appearance of the top screen's mark (`PhoneStackMark.onAppear`) ends it.
    @ObservationIgnored private var previous: [PhoneStackItem]?
    @ObservationIgnored private var acked = true
    /// trial/root-settle (round 16aa, on same-pass): when the last path was handed. The stale rule above held only until the new top screen appeared; the
    /// minimal trial's record shows the system writing the path minus its top 17 ms AFTER the pushed page appeared (36 ms after the push), and trial B's
    /// guard, which dropped such a write for a settle time, lost no page in 4 checks. So the stale rule also holds for `settleMs` after the last hand.
    @ObservationIgnored private var handedAt: Date?
    /// The settle time, ms: the old guard's value (root round 16h, 450), kept by trial B with no page lost. The system's push runs about a third of a second;
    /// Apple publishes no figure, so the trace's `pushed` and `appeared` times are the measure. For the trial only: before a merge it becomes a ledger row
    /// (docs/CONSTANTS.md) read through the generated constants.
    static let settleMs = 450
    /// How many moves the record keeps. Test copies: 400, the whole walk of a driven check, so a page's first loss is in it (lead, 20 Nov: the contacts
    /// records held the last 30 and cut the first push off). A Release build keeps 30, as before (round 16v: they fit on one FAIL line).
    #if DEBUG
    static let logCap = 400
    #else
    static let logCap = 30
    #endif
    /// The last moves of the stack, newest last (`rows iphone-root.stack`): each path given, each write of the system taken, with its path.
    @ObservationIgnored private(set) var log: [[String: Any]] = []
    /// Root, 20 Nov (merge 21's second pass, contacts run 1): a system write named stale or behind is NOT taken, but the system may already have moved
    /// its own screen (the record: the person's page appeared, the stale write 21 ms later, the page gone 14 ms after it; the router kept the page).
    /// The body reads this count, so a bump hands the router's path again and the stack draws it back. Bumped only by the one-shot reconcile after a
    /// drop (PhoneStackReconcile, the lead's ruling of 20 Nov 16:1x): never at the drop itself (trial22c: the system popped the re-drawn page again
    /// in the same millisecond, contacts red in 2 of 4).
    private(set) var resync = 0
    /// While true, a path change is drawn WITHOUT the system's push (the stack's transaction): the opening's veil is the only movement when the
    /// panes push a mail into the stack in the same frames (PhoneSideStack). Set and cleared by the veil only.
    var quietPush: Bool { get { veilQuiet || DuoPanesLineOpen.shared.quiet(shown: shown, new: PhoneRouter.shared.nav.path) } set { veilQuiet = newValue } }; private var veilQuiet = false   // M1: and the line's own push and pop on the two panes
    /// A person's back swipe has just finished (PhoneBackSwipe): the system's next write is that pop, taken as it is, never as a stale or
    /// behind write (the lead's s6, 0c64ab835: the pop to Mailboxes was dropped as stale, the router and the column stayed on the list).
    var fingerPop = false
    /// Test copies only (`stack system-pop-stale`): a path the binding hands INSTEAD of the router's, once, so the system's screen really goes back.
    @ObservationIgnored private(set) var testForced: [PhoneStackItem]?
    private(set) var testRedraw = 0

    /// The path the NavigationStack draws now.
    func path(_ target: [PhoneStackItem]) -> [PhoneStackItem] { shown ?? target }

    /// N1.5 (unit N1 round 3): every call of the binding's `get` (served `hand_calls`); never observed, it changes during the view's update.
    @ObservationIgnored private(set) var handCalls = 0

    /// The binding's `get`: the path handed to the stack, remembered for `systemSet`.
    func hand(_ path: [PhoneStackItem]) -> [PhoneStackItem] {
        handCalls &+= 1
        if let forced = testForced { return forced }   // `stack system-pop-stale` only: the system's screen goes back, the record untouched
        if path != handed {
            previous = handed; handed = path; acked = false; handedAt = Date(); fingerPop = false; pushedAwaitingHand = false; builtSinceHand = []   // a new hand ends a finger's pop (and N1.11's wait)
            note("hand", path)   // N1.5: the moment the binding is read with a new path, with the system's own state (note)
            if previous?.last != path.last { PhoneStackReconcile.shared.netArm(self, grows: path.count > (previous?.count ?? 0)) }   // N1.6: a new top: the net checks it (N1.10: a push also early)
        }
        return path
    }

    /// `PhoneStackMark.onAppear`: the screen on top of the handed path is on the phone; the older path is no longer a stale write.
    func acknowledge(_ markId: String, token: Int) {
        guard let last = handed?.last, markId == "iphone-root.page." + Self.names([last]).joined(), token == last.token else { return }
        acked = true
    }

    /// The router's path (with each owner's pages) changed: give it to the stack, at once (called from `.onChange`, after the render pass).
    /// `by`: who handed it (unit N1 round 2: "root", the root's onChange; "router", the router's settle), for the trace only.
    func follow(_ target: [PhoneStackItem], by: StaticString = "root") {
        let act: String
        if let now = shown {
            if target == now { act = "same" }   // nothing to give: the path shown already (the hand dropped)
            else { act = target.count > now.count && Array(target.prefix(now.count)) == now ? "pushed" : "given"; shown = target }
        } else { act = "first"; shown = target }
        PhoneNavTrace.hand("pace.follow:92", by, act, target)   // N1.4: what the pace did with the hand (took: first, pushed, given; dropped: same)
        if act != "same" { note(act, target) }; if act == "pushed" { pushedAwaitingHand = true }   // N1.11: a push now waits for its hand
    }

    /// N1.2 (unit N1 round 2): how many hands the router's settle gave that moved `shown`. The root's body reads it, so a settle draws the stack again
    /// even when the root's onChange of `target` does not run (s122). Bumped only when the hand was taken.
    private(set) var routerHands = 0

    /// N1.11 (unit N1 round 4): a `pushed` given and its `hand` (the binding read with that path) not yet come.
    @ObservationIgnored private var pushedAwaitingHand = false
    /// N1.11: how often a page of the path was BUILT between a `pushed` and its `hand` (served `built_before_hand`): the search's signature in s168
    /// (`pushed; built inbox; hand`); the list's open reads `pushed; hand; built ...` and leaves it at 0.
    @ObservationIgnored private(set) var builtBeforeHand = 0
    /// N1.10: the tokens of the pages built since the last hand (the net's early look: something built, but not the top).
    @ObservationIgnored private(set) var builtSinceHand: Set<Int> = []
    /// The top item of the path last handed.
    var handedTop: PhoneStackItem? { handed?.last }

    /// The router settled on a new path (PhoneRouter.settle, its own turn): the hand reaches `follow` once, at once.
    func routerSettled(_ target: [PhoneStackItem]) {
        let was = shown
        follow(netForm(target), by: "router")
        if shown != was { routerHands &+= 1 }
    }

    /// N1.6 THE NET'S HAND (unit N1 round 3). Handing the same path again is no change for the NavigationStack (equal items: nothing to push), so the
    /// net hands the top item under a NEW token: the stack sees its old top item replaced by a new one and pushes that page. A replacement token is
    /// negative, from the net's own counter, so it never equals a token PhoneStackTokens draws (positive, only growing). It holds while the original
    /// item stays on the path (`netForm`, applied to every path handed: the root's body and the router's hand), so the page keeps one identity.
    @ObservationIgnored private var netTokens: [Int: Int] = [:]
    @ObservationIgnored private var netNext = -1
    /// Bumped by each net hand; the root's body reads it, so the stack is handed the new form at once.
    private(set) var netGen = 0

    /// The path with the net's replacement tokens (none in a healthy walk: the path as given).
    func netForm(_ items: [PhoneStackItem]) -> [PhoneStackItem] {
        guard !netTokens.isEmpty else { return items }
        let present = Set(items.map(\.token))
        netTokens = netTokens.filter { present.contains($0.key) }   // an item that left the path drops its replacement
        return items.map { item in
            switch item {
            case .route(let r, let t): .route(r, token: netTokens[t] ?? t)
            case .page(let owner, let v, let t): .page(owner: owner, v, token: netTokens[t] ?? t)
            }
        }
    }

    /// One net hand: the handed top under a new token; the record line `net-hand`. Returns the reconcile key of the top now handed.
    func netHand(_ act: String = "net-hand") -> String? {
        guard let top = handed?.last else { return nil }
        let original = netTokens.first { $0.value == top.token }?.key ?? top.token
        let token = netNext
        netNext -= 1
        netTokens[original] = token
        note(act, handed ?? [])
        netGen &+= 1
        return PhoneStackReconcile.key("iphone-root.page." + Self.names([top]).joined(), token)
    }

    /// The system moved the stack (Back, a swipe back). A write of the path the stack was given is no move; any other is taken as shown, logged
    /// with its path, then handed to the router and to the parts' page paths.
    func systemSet(_ items: [PhoneStackItem], router: PhoneRouter) {
        guard items != shown else { return }   // the system repeating the given path: no move, not logged (it would crowd the log)
        if fingerPop {
            fingerPop = false   // the write that follows a finger's pop: taken (its transition's end checks the depth again: fingerFinished)
            note("system-took-finger", items); shown = items; PhoneRegistry.stackPathChanged(items, router: router); return
        }
        // the stack writing back the path it was handed while `shown` already moved ahead: an echo, no move (logged with its path)
        if let h = handed, items == h { note("system-echo", items); return }
        // round 16ab: the router already moved past the path last handed (a reset, a door) and the new one is not handed yet: the write is about a path the
        // router left, never a person's Back on the screen now due
        if let h = handed, Self.routes(h) != PhoneCover.stacked(router.nav.path).map(PhoneThreadInPlace.stackForm) { note("system-behind", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }
        // the path handed before the last one, or a shorter piece of it, written before the new top screen appeared or within the settle time: stale, no Back
        // (a person cannot press Back on a screen not yet shown). The shorter piece is round 16ab's: a reset from People ([people] -> [inbox], a replace)
        // leaves the old path minus its top, the empty path, and taken it put the router on Mailboxes (the contacts check's reset stop, K18)
        if let p = previous, Self.isPrefix(items, of: p), !acked || withinSettle { note("system-stale", items); PhoneStackReconcile.shared.dropped(self, sinceHandMs: sinceHandMs); return }
        // the hold rule (PhoneRegistry.holds): a pop by the system of a page that says it must not leave now is refused, the router's path handed again
        if let was = shown, items.count < was.count, case .route(let top, _)? = was.last, !items.contains(where: { $0.token == was.last?.token }),
           PhoneRegistry.holds(top) {
            note("system-held", items); rehand(); return
        }
        note("system-took", items)
        shown = items
        PhoneRegistry.stackPathChanged(items, router: router)
    }

    /// A finger's pop has completed with `depth` controllers on the stack (Mailboxes the first): the path shown is the first depth − 1 items,
    /// whatever the system wrote before (on the phone its write came before the finger's end and was dropped as stale: join34's f6).
    func fingerFinished(depth: Int) {
        fingerPop = false
        guard let now = shown, now.count > max(0, depth - 1) else { return }
        let items = Array(now.prefix(max(0, depth - 1)))
        note("finger-reconciled", items)
        shown = items
        PhoneRegistry.stackPathChanged(items, router: PhoneRouter.shared)
    }

    /// Less than `settleMs` since the last path was handed.
    private var withinSettle: Bool { sinceHandMs < Double(Self.settleMs) }
    /// Milliseconds since the last path was handed (a large number before the first).
    var sinceHandMs: Double { handedAt.map { Date().timeIntervalSince($0) * 1000 } ?? .greatestFiniteMagnitude }

    /// The reconcile's key of the top of the path last handed (PhoneStackMark's id and token); nil for the root alone.
    var handedTopKey: String? { handed?.last.map { PhoneStackReconcile.key("iphone-root.page." + Self.names([$0]).joined(), $0.token) } }
    /// The reconcile's one hand: the router's path again (the body reads `resync`), with its record line.
    func rehand() { note("reconcile", handed ?? []); resync &+= 1 }
    func noteReconcile(_ act: String) { note(act, handed ?? []) }

    /// `stack system-back` (test copy only, Verbs.swift): plays the system's write of the handed path minus its top through the binding's set path, as
    /// the swipe back or the system's own control writes it. The write, not a finger's swipe (that stays the owner's, on the phone).
    func systemBackForTest(router: PhoneRouter) -> [String] {
        guard let now = handed, !now.isEmpty else { return [] }
        let back = Array(now.dropLast())
        systemSet(back, router: router)
        return Self.names(back)
    }

    /// `stack system-previous` (test copy only): plays the system's write of the path handed BEFORE the last one (the stale copy of the minimal trial).
    func systemPreviousForTest(router: PhoneRouter) -> [String] {
        guard let p = previous else { return [] }
        systemSet(p, router: router)
        return Self.names(p)
    }

    /// `stack system-pop-stale [ms]` (test copy only, 20 Nov): replays merge 21's contacts record, or a person's swipe back inside the settle time.
    /// The binding hands the path handed before the last one, so the system's screen REALLY goes back (the shown page leaves); `ms` later (80 by
    /// default), inside the settle time, the system's write of that shorter path arrives and is dropped. The router keeps its path; only the
    /// production reconcile (PhoneStackReconcile) can bring the page back: clearing the forced path is not observed, and the verb hands nothing.
    func systemPopStaleForTest(router: PhoneRouter, delayMs: Int = 80) -> [String] {
        guard let p = previous else { return [] }
        testForced = p
        testRedraw &+= 1
        DispatchQueue.main.asyncAfter(deadline: .now() + Double(delayMs) / 1000) { [self] in
            testForced = nil
            systemSet(p, router: router)
        }
        return Self.names(p)
    }

    /// `stack system-empty` (test copy only, round 16ab): plays the system's write of the EMPTY path (Mailboxes alone). After `fixture reset` from a screen
    /// pushed on Mailboxes ([people] -> [inbox], a replace, not a push), the old path minus its top is empty: equal to neither the handed path nor the one
    /// handed before it, so b726c0132's stale rule let it through and the router landed on Mailboxes (the contacts check's reset stop).
    func systemEmptyForTest(router: PhoneRouter) -> [String] {
        systemSet([], router: router)
        return []
    }

    private func note(_ act: String, _ items: [PhoneStackItem]) {
        var entry: [String: Any] = ["at_ms": Int(Date().timeIntervalSince1970 * 1000), "act": act, "path": Self.names(items)]
        #if os(macOS) || DEBUG
        // 20 Nov (lead, trial22c): what decides the lost page. For each move: the items with their identity (token and the page value's hash), the
        // path handed before, and the router's path at that moment; a system write so shows its path before and after, and whether an item's
        // value changed between the push and the pop (same token, another hash).
        entry["ids"] = Self.ids(items)
        entry["handed"] = Self.ids(handed ?? [])
        entry["router"] = PhoneRouter.shared.nav.path.map(\.surfaceName)
        #if os(iOS)
        // N1.5: the system's own stack at this moment, through what PhoneBackSwipe serves: its controllers' count and whether a transition runs.
        // The top controller's identity is not served there (PhoneBackSwipe.swift:24 `private weak var nav`): `nav_top` is not recorded.
        entry["nav_depth"] = PhoneBackCounts.live()["back_depth"] ?? -1
        entry["nav_moving"] = PhoneBackSwipe.shared.coordinator != nil
        #endif
        #endif
        log.append(entry); PhoneSwipeTrace.wrote(act)   // KS1-A: a write the pace took or dropped, the finger's swipe's moment
        if log.count > Self.logCap { log.removeFirst(log.count - Self.logCap) }
    }

    /// Root round 16v, the kind 1 instrument (lead's go): a destination BUILT, a page's mark APPEARED or GONE, the FOOT bar's height for a word. Test
    /// copy only: on a Release iPhone these calls do nothing (the guard), so the record keeps its moves alone.
    /// Each item as name#token, a page with its value's hash (`iphone-people.page#66:h1234`): one identity per item, the hash says a value changed.
    static func ids(_ items: [PhoneStackItem]) -> [String] {
        items.map { item in
            switch item {
            case .route(let r, let t): "\(r.surfaceName)#\(t)"
            case .page(let owner, let v, let t): "\(owner).page#\(t):h\(abs(v.hashValue) % 100_000)"
            }
        }
    }

    func traceBuilt(_ item: PhoneStackItem) {
        if pushedAwaitingHand { builtBeforeHand &+= 1 }; builtSinceHand.insert(item.token)   // N1.11; N1.10
        #if os(macOS) || DEBUG
        note("built " + Self.names([item]).joined() + " #\(item.token) on " + (shown.map(Self.names) ?? []).joined(separator: ">"), [])
        #endif
    }

    func traceMark(_ act: String, _ id: String, token: Int) {
        #if os(macOS) || DEBUG
        note(act + " " + id + " #\(token)", [])
        #endif
    }

    func traceFoot(_ surface: String, _ height: CGFloat) {
        #if os(macOS) || DEBUG
        note("foot \(surface) \(Int(height.rounded()))", [])
        #endif
    }

    /// The routes of a stack path, its pages left out: what the router holds.
    static func routes(_ items: [PhoneStackItem]) -> [PhoneRoute] {
        items.compactMap { if case .route(let r, _) = $0 { r } else { nil } }
    }

    /// `items` is `of` itself or `of` with its last items dropped.
    static func isPrefix(_ items: [PhoneStackItem], of: [PhoneStackItem]) -> Bool {
        items.count <= of.count && Array(of.prefix(items.count)) == items
    }

    static func names(_ items: [PhoneStackItem]) -> [String] {
        items.map { item in
            switch item {
            case .route(let r, _): r.surfaceName
            case .page(let owner, _, _): owner + ".page"
            }
        }
    }

    /// `rows iphone-root.stack`: one row, the router's path, the path the stack shows now, and its last 64 moves.
    func row(router: PhoneRouter) -> [String: Any] {
        let r = PhoneStackReconcile.shared
        return ["router": router.nav.path.map(\.surfaceName), "shown": shown.map(Self.names) ?? [], "log": log, "on_inbox": router.onInbox,
                "shown_top": r.visible.last ?? "", "handed_top": handedTopKey ?? "", "reconcile_hands": r.hands, "reconcile_faults": r.faults,
                "quiet_push": quietPush, "finger_pop": fingerPop, "hand_calls": handCalls, "net_on": r.netOn, "built_before_hand": builtBeforeHand].merging(PhoneBackCounts.row()) { a, _ in a }
    }
}
