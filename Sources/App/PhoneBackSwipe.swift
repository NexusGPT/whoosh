import SwiftUI
#if os(iOS)
import UIKit
#endif

/// THE BACK SWIPE (the owner, 21 Nov 10:3x; the lead's design of the same hour). ONE gesture, the SYSTEM'S OWN interactive pop of the one
/// NavigationStack wherever the screen is a pushed page: the page follows the finger, the page under it moves with the system's look, a release
/// past the middle or with speed completes, a shorter one returns. The pages hide the system's bar (`phoneBarHidden`), and a hidden bar makes the
/// navigation controller's own delegate refuse the pop; so the frame puts ITS delegate in front of both of the controller's pop recognizers
/// (`interactivePopGestureRecognizer`, the leading edge; on iOS 26 and later `interactiveContentPopGestureRecognizer`, anywhere on the content)
/// and decides whether a pop may BEGIN; the content pop runs with the page's own pans (one recognizer does the work, the edge pop keeps the
/// system's behaviour); taps and presses keep the controller's own answers. Back is what the stack's pop means: the open mail to the list, the list to Mailboxes, a page to the one
/// before; the reply is drawn ON the mail's page (PhoneCoverHost on the top destination), so it leaves with it and keeps its draft (the router
/// drops the route, its `leave` keeps the words). Refused: Mailboxes (nothing under it), a held page (PhoneRegistry.holds), a sheet open (it
/// closes downward), the search drawn in place in the inbox (its own back: phoneInPlaceBack). On a list whose lines swipe sideways
/// (SwipesPhone/SwipeRow.swift `drag`: a drag that starts within its `edgeGuard` of the leading edge is left to the back) the content pop is
/// granted only from inside that guard, as Apple Mail's edge rule.
#if os(iOS)
/// The delegate in front of the controller's own: `shouldBegin` is the frame's rule, everything else is the controller's.
@MainActor
final class PhoneBackSwipe: NSObject, UIGestureRecognizerDelegate {
    static let shared = PhoneBackSwipe()
    private weak var nav: UINavigationController?
    /// The one stack's transition now, if one runs (PhoneStackSettle: what waits for the page to arrive).
    var coordinator: UIViewControllerTransitionCoordinator? { nav?.transitionCoordinator }
    private var own: [ObjectIdentifier: UIGestureRecognizerDelegate] = [:]
    /// Where each pop recognizer's touch went down (the touch itself, at `shouldReceive`), in the stack's view: the lead's f6 (0c64ab835) read
    /// 25.33 for a finger at x 1 from "location less translation" on the phone.
    private var touchDown: [ObjectIdentifier: CGPoint] = [:]
    /// T1.3: the arrival's end is awaited for a kept ask (one completion per transition).
    private var lateWaits = false

    func attach(_ nav: UINavigationController) {
        self.nav = nav
        PhoneBackCounts.hooked = true
        PhoneBackCounts.live = { [weak self] in self?.live() ?? [:] }
        reassert()
    }

    /// The pop recognizers of the one stack.
    private var pops: [UIGestureRecognizer] { Self.pops(of: nav) }

    /// The pop recognizers of a navigation controller (the one stack's, or the one the row finds before the frame is attached).
    private static func pops(of nav: UINavigationController?) -> [UIGestureRecognizer] {
        guard let nav else { return [] }
        var all: [UIGestureRecognizer] = []
        if let edge = nav.interactivePopGestureRecognizer { all.append(edge) }
        if #available(iOS 26.0, *), let content = nav.interactiveContentPopGestureRecognizer { all.append(content) }
        return all
    }

    /// Puts the frame's delegate back in front and the recognizers on: the system may set its own again (a push, a bar hidden). Called at
    /// every page's appearance (PhoneStackMark); finds the controller from the window when the root's hook did not.
    func reassert() {
        if nav == nil, let found = Self.findNav() { attach(found); return }
        guard nav != nil else { lookAgain(); return }   // back_hook stays false; refusedWhy is the asks' own word
        for g in pops {
            if g.delegate !== self {
                if let d = g.delegate { own[ObjectIdentifier(g)] = d }
                g.delegate = self
                g.addTarget(self, action: #selector(moved(_:)))
            }
            if !g.isEnabled { g.isEnabled = true }
        }
    }

    /// RULING G2 (unit D3 round 3; the lead's s116, s129, s135 on the closed Duo: on the list the edge swipe never went to Mailboxes, the record
    /// `asked 0` and no `back_depth` at rest, while with a mail open `back_depth` 3). Read, not proven on a device: the frame's delegate is put in
    /// front only by `attach`, which runs from the stack root's hook (Mailboxes' page: never loaded when the stack opens on the list) or from a
    /// page's appearance (`reassert`, PhoneStackMark). The list's appearance at a launch comes before the stack's controller stands in the
    /// window, so `findNav` finds none, and no later page appears while the person stays on the list: the controller keeps its own delegate,
    /// which refuses every pop under the hidden bar, and ours is never asked. A look that finds none looks again on the next turns of the main
    /// queue, at most `lookTries` times per miss; nothing runs per frame and nothing once attached.
    private static let lookTries = 8
    private var looks = 0
    private func lookAgain() {
        guard looks < Self.lookTries else { looks = 0; return }
        looks += 1
        DispatchQueue.main.async { [weak self] in
            guard let self else { return }
            if self.nav == nil { self.reassert() } else { self.looks = 0 }
        }
    }

    private func live() -> [String: Any] {
        ["back_recognizers": pops.count, "back_delegate_ours": pops.allSatisfy { $0.delegate === self }, "back_enabled": pops.allSatisfy(\.isEnabled),
         "back_depth": nav?.viewControllers.count ?? 0]
    }

    /// G3 (unit D3 round 3; the lead's s135 on the closed Duo: at rest on the list the row served no back_depth, back_enabled, back_recognizers,
    /// and `asked 0` could not tell a refused swipe from one that never reached the app): the stack's facts at every read, the frame attached
    /// or not (then the controller the window holds, only looked at: nothing is attached by a read), and what the last touch came to.
    func facts() -> [String: Any] {
        let found = nav ?? Self.findNav()
        let all = Self.pops(of: found)
        let ours = !all.isEmpty && all.allSatisfy { $0.delegate === self }
        let touch = !PhoneBackFacts.lastTouch.isEmpty ? PhoneBackFacts.lastTouch
            : (ours ? "none yet" : "none: the frame's delegate is not in front of the pop recognizers")
        return ["back_recognizers": all.count, "back_delegate_ours": ours, "back_enabled": !all.isEmpty && all.allSatisfy(\.isEnabled),
                "back_depth": found?.viewControllers.count ?? 0, "back_nav_found": found != nil, "back_attached": nav != nil,
                "back_last_touch": touch, "back_touch_offers": PhoneBackFacts.offers,
                "nav_top": found?.topViewController.map { Int(UInt(bitPattern: ObjectIdentifier($0).hashValue) % 100_000) } ?? 0,   // G7 (unit D3 round 4): the top controller's identity as a short number, read only
                // D5.5 (unit D5): the finger's pop handed to the list beside the mail (DuoPanesState), read only; served here until the panes'
                // own row (DuoPanesFeature.swift, not this unit's) takes the same four names
                "pop_travel": Double(DuoPanesState.shared.popTravel), "pop_moves": DuoPanesState.shared.popMoves,
                "pop_finished": DuoPanesState.shared.popFinished, "pop_cancelled": DuoPanesState.shared.popCancelled,
                "pop_source": DuoPanesState.shared.popSource, "pop_end_ms": DuoPanesState.shared.popEndMs]   // D5.9
    }

    /// The one stack's navigation controller from the windows (the first in the root controllers' children; sheets are not searched).
    private static func findNav() -> UINavigationController? {
        let roots = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows).compactMap(\.rootViewController)
        for r in roots { if let n = search(r) { return n } }
        return nil
    }

    private static func search(_ vc: UIViewController) -> UINavigationController? {
        if let n = vc as? UINavigationController { return n }
        for c in vc.children { if let n = search(c) { return n } }
        return nil
    }

    private func isContentPop(_ g: UIGestureRecognizer) -> Bool {
        if #available(iOS 26.0, *) { return g === nav?.interactiveContentPopGestureRecognizer }
        return false
    }

    /// May this pop begin now (the frame's rule, PhoneBackCounts.refusal)? The content pop also only for a sideways move toward the back.
    func gestureRecognizerShouldBegin(_ g: UIGestureRecognizer) -> Bool {
        PhoneBackCounts.asked += 1; BackgroundWork.noteOwnerActivity()   // ST4 S2: a back swipe's start, granted or refused, is the owner acting
        // G3: what the last touch came to, from the answer this ask gives (every way out of this function sets refusedWhy)
        defer { PhoneBackFacts.lastTouch = "asked (\(PhoneBackCounts.lastRecognizer)): " + (PhoneBackCounts.refusedWhy.isEmpty ? "granted" : "refused, " + PhoneBackCounts.refusedWhy) }
        defer { if !PhoneBackCounts.refusedWhy.isEmpty { PhoneActLog.backRefused(why: PhoneBackCounts.refusedWhy, rec: PhoneBackCounts.lastRecognizer, surface: PhoneFrameKeys.topSurface, x: PhoneBackCounts.startX) } }   // unit U1
        let content = isContentPop(g)
        PhoneBackCounts.lastRecognizer = content ? "content" : "edge"
        guard let nav else { PhoneBackCounts.refusedWhy = "not found"; return false }
        // where the finger STARTED (now less how far it moved), from the stack's leading edge; the direction is the system's own test
        var start: CGFloat = 0
        if let x = touchDown[ObjectIdentifier(g)]?.x {
            start = nav.view.effectiveUserInterfaceLayoutDirection == .rightToLeft ? nav.view.bounds.width - x : x
        }
        PhoneBackCounts.startX = Double(start); if DuoPaneDrag.shared.tabOwns(start) { PhoneBackCounts.refusedWhy = "duo-list-tab"; return false }   // D1a: with the list gone the left edge brings it back
        // UNIT T1.1, T1.4 (s291: a finger's back that landed while a page arrived was dropped): UIKit cannot start a pop inside a push, so the
        // answer stays no; a page that ARRIVES keeps the ask for the arrival's end (keepLate); a page that LEAVES refuses (it already goes back)
        if let c = nav.transitionCoordinator {
            if Self.arrives(c, in: nav) {
                PhoneBackCounts.refusedWhy = "arriving, kept"; keepLate(contentPop: content, startX: start, c); return false
            }
            PhoneBackCounts.refusedWhy = "leaving"; return false
        }
        // two panes, the search open over the kept mail: the system's pop would take the mail away; the in-place back closes the search instead
        guard !PhoneRouter.shared.nav.searchKeepsMail else { PhoneBackCounts.refusedWhy = "search-keeps-mail"; return false }
        let why = PhoneBackCounts.ask(depth: nav.viewControllers.count, contentPop: content, startX: start)   // KS1-D: a cover's back is its way out
        PhoneBackCounts.refusedWhy = why
        if why.isEmpty { PhoneBackCounts.granted += 1; MailboxesBuild.shared.now() }   // L2.1: a back swipe's start builds the stack root's lists
        return why.isEmpty
    }

    /// T1: a push brings a page IN: the page it covers (`from`) stays in the stack, under the arriving `to` at its top. A pop takes `from` out.
    private static func arrives(_ c: UIViewControllerTransitionCoordinator, in nav: UINavigationController) -> Bool {
        guard let from = c.viewController(forKey: .from) else { return false }
        return nav.viewControllers.contains(from) && c.viewController(forKey: .to) === nav.topViewController
    }

    /// T1.1, T1.3: the ask kept, one at most (a newer one replaces it); the arrival's end is awaited once, by the transition's own completion (no
    /// timer, nothing per frame).
    private func keepLate(contentPop: Bool, startX: CGFloat, _ c: UIViewControllerTransitionCoordinator) {
        PhoneBackCounts.lateAsk = (contentPop, Double(startX))
        PhoneBackCounts.lateKept += 1
        guard !lateWaits else { return }
        lateWaits = true
        c.animate(alongsideTransition: nil) { [weak self] context in self?.lateEnded(cancelled: context.isCancelled) }
    }

    /// T1.2: at the arrival's end the kept ask is judged by the SAME rule as a live ask, with the stack as it stands then; granted, the router's
    /// Back once (the act of the frame's top back link, PhoneTopLine `PhoneRouter.shared.send(.back)`, with the stack's own movement); refused,
    /// counted under that rule's reason. A cancelled arrival drops it.
    private func lateEnded(cancelled: Bool) {
        lateWaits = false
        guard let ask = PhoneBackCounts.lateAsk else { return }
        PhoneBackCounts.lateAsk = nil
        guard !cancelled, let nav else { return }
        let why = PhoneRouter.shared.nav.searchKeepsMail ? "search-keeps-mail" : PhoneBackCounts.refusal(depth: nav.viewControllers.count, contentPop: ask.contentPop, startX: CGFloat(ask.startX))
        let surface = PhoneFrameKeys.topSurface
        if why.isEmpty {
            PhoneBackCounts.lateDone += 1; PhoneBackCounts.refusedWhy = ""
            PhoneActLog.backLate(outcome: "done", surface: surface)
            PhoneRouter.shared.send(.back)
        } else {
            PhoneBackCounts.lateRefused += 1; PhoneBackCounts.refusedWhy = why
            PhoneActLog.backRefused(why: why, rec: PhoneBackCounts.lastRecognizer, surface: surface, x: ask.startX)
        }
    }

    /// ONE RECOGNIZER DOES THE WORK, THE CONTENT POP (the lead's decision, 13:2x, after the finger run on 6e672be7a: the content pop went back
    /// and returned; the edge pop, made first, swallowed a fast edge swipe and never began). The content pop is granted from any start, the edge
    /// included; it runs WITH a scroll view's pan and the page's own drags, never waiting for them; taps and presses keep the controller's
    /// answers. The edge pop keeps the system's own behaviour entirely: it never makes another gesture wait.
    private func isPop(_ o: UIGestureRecognizer) -> Bool { o === nav?.interactivePopGestureRecognizer || isContentPop(o) }

    private static func isPress(_ o: UIGestureRecognizer) -> Bool { o is UITapGestureRecognizer || o is UILongPressGestureRecognizer }

    private func weigh(_ o: UIGestureRecognizer) {
        let name = String(describing: type(of: o))
        if !PhoneBackCounts.rivals.contains(name) { PhoneBackCounts.rivals = Array((PhoneBackCounts.rivals + [name]).suffix(6)) }
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith o: UIGestureRecognizer) -> Bool {
        weigh(o)
        if isContentPop(g), !isPop(o), !Self.isPress(o) { return true }
        return own[ObjectIdentifier(g)]?.gestureRecognizer?(g, shouldRecognizeSimultaneouslyWith: o) ?? false
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRequireFailureOf o: UIGestureRecognizer) -> Bool {
        weigh(o)
        if isContentPop(g), !isPop(o), !Self.isPress(o) { return false }   // the content pop never waits for the page's pans
        return own[ObjectIdentifier(g)]?.gestureRecognizer?(g, shouldRequireFailureOf: o) ?? false
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldBeRequiredToFailBy o: UIGestureRecognizer) -> Bool {
        weigh(o)
        return own[ObjectIdentifier(g)]?.gestureRecognizer?(g, shouldBeRequiredToFailBy: o) ?? false
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        PhoneBackFacts.offers += 1; PhoneBackFacts.lastTouch = "received (\(isContentPop(g) ? "content" : "edge")), not asked"   // G3
        // the list pane's own edge swipe is the panes part's: a touch that begins outside the stack's half (the side pane) is never ours
        if let view = nav?.view, !view.bounds.contains(touch.location(in: view)) { PhoneBackCounts.refusedWhy = "side-pane-touch"; return false }
        if let view = nav?.view { touchDown[ObjectIdentifier(g)] = touch.location(in: view) }
        return own[ObjectIdentifier(g)]?.gestureRecognizer?(g, shouldReceive: touch) ?? true
    }

    /// A pop begun by a finger: counted, then how it ended (the system's transition says whether it was cancelled).
    @objc private func moved(_ g: UIGestureRecognizer) {
        if g.state == .changed { handTravel(g); return }   // D5.1, D5.6: the pop's move, handed to the list beside the mail
        guard g.state == .began else { return }
        DuoPanesState.shared.popBegan(AppModel.shared, reduceMotion: UIAccessibility.isReduceMotionEnabled); PhoneSwipeTrace.began(); PhoneSwipeOwner.shared.began()   // D5.1: handed only for the mail beside the list
        PhoneBackCounts.started += 1
        PhoneBackFacts.lastTouch += ", began"   // G3
        DispatchQueue.main.async { [weak self] in
            if self?.nav?.transitionCoordinator == nil { DuoPanesState.shared.popAbandoned() }   // no pop ran: nothing handed
            guard let coordinator = self?.nav?.transitionCoordinator else { return }
            coordinator.notifyWhenInteractionChanges { context in
                if context.isCancelled { PhoneBackCounts.cancelled += 1 } else { PhoneBackCounts.finished += 1; PhoneStackPace.shared.fingerPop = true }
                PhoneBackSwipe.handEnd(context); PhoneSwipeTrace.lifted(finished: !context.isCancelled); PhoneSwipeOwner.shared.lifted(finished: !context.isCancelled, seconds: Double(context.transitionDuration))   // D5.2: the list's travel ends with the pop, in its own remaining time
            }
            // the lead's f6 on the phone (join34): the system's write of the pop came BEFORE the finger's end was told, so it was dropped as
            // stale and the frame stayed on the list. When the pop's transition has completed, the controller's own depth is the truth: the
            // stack's path is set to it, whichever write came first
            coordinator.animate(alongsideTransition: nil) { context in
                guard !context.isCancelled, let depth = self?.nav?.viewControllers.count else { return }
                PhoneStackPace.shared.fingerFinished(depth: depth); PhoneSwipeTrace.completed(); PhoneSwipeOwner.shared.clear("completed"); PhoneSwipeCut.ends()   // KS1-A, KS1-B, KS1-C: the swipe's moment, the keys' owner ends
            }
        }
    }
}

extension PhoneBackSwipe {
    /// D5.1, D5.3, D5.6 (round 2): the travel of THIS event: the pop recognizer's own translation at this event over the stack's width, in the
    /// stack's direction (a right-to-left stack pops toward the left), 0 to 1. Round 1 read the transition's `percentComplete` here, which the
    /// system moves for this event only after this action (the lead's film s181: the list one event behind). A recognizer that is no pan falls
    /// back to `percentComplete` (`pop_source` says which). One number per move; nothing when no pop of the mail beside the list runs.
    fileprivate func handTravel(_ g: UIGestureRecognizer) {
        guard DuoPanesState.shared.popRunning else { return }
        if let pan = g as? UIPanGestureRecognizer, let view = nav?.view, view.bounds.width > 0 {
            let x = pan.translation(in: view).x
            let along = view.effectiveUserInterfaceLayoutDirection == .rightToLeft ? -x : x
            DuoPanesState.shared.popSource = "translation"
            DuoPanesState.shared.popMoved(along / view.bounds.width)
            return
        }
        guard let c = coordinator, c.isInteractive else { return }
        DuoPanesState.shared.popSource = "percent"
        DuoPanesState.shared.popMoved(c.percentComplete)
    }

    /// D5.2, D5.7 (round 2): the finger lifted. Finished, the travel goes on to the end; cancelled, back; in the time the system's own
    /// interactive transition takes for what is left. UIKit's documented model of an interactive transition (UIPercentDrivenInteractiveTransition,
    /// `completionSpeed`: "the speed of the transition animation when the interaction is complete", default 1; the coordinator's context gives it as
    /// `completionVelocity`, "the starting velocity to use for any completion animations"): the rest of the animation runs at that speed, so it
    /// takes `transitionDuration` times what is left of `percentComplete`, divided by `completionVelocity`. Round 1 left out the division, so
    /// the list ended later than the mail (film s181: one frame for the mail, four more for the list). On the `completionCurve` as before.
    static func handEnd(_ c: UIViewControllerTransitionCoordinatorContext) {
        guard DuoPanesState.shared.popRunning else { return }
        let left = c.isCancelled ? c.percentComplete : 1 - c.percentComplete
        let speed = c.completionVelocity > 0 ? Double(c.completionVelocity) : 1   // 0 or less is no speed UIKit runs at: the documented default 1
        let d = max(0, Double(c.transitionDuration) * Double(left) / speed)
        DuoPanesState.shared.popEndMs = Int((d * 1000).rounded())   // D5.9
        let curve: Animation
        switch c.completionCurve {
        case .easeIn: curve = .easeIn(duration: d)
        case .easeOut: curve = .easeOut(duration: d)
        case .linear: curve = .linear(duration: d)
        default: curve = .easeInOut(duration: d)
        }
        DuoPanesState.shared.popEnded(finished: !c.isCancelled, animation: d > 0 ? curve : nil)
    }
}

/// Placed in the stack's root: its controller's navigation controller is the one stack's.
struct PhoneBackSwipeHook: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> Hook { Hook() }
    func updateUIViewController(_ hook: Hook, context: Context) { hook.attach() }

    final class Hook: UIViewController {
        override func didMove(toParent parent: UIViewController?) { super.didMove(toParent: parent); attach() }
        override func viewDidAppear(_ animated: Bool) { super.viewDidAppear(animated); attach() }
        func attach() { if let nav = navigationController { PhoneBackSwipe.shared.attach(nav) } else { PhoneBackSwipe.shared.reassert() } }
    }
}
#endif

/// G3 (unit D3 round 3): the back record's facts for the row `iphone-root.stack` (PhoneBackCounts.row), on every platform. Written only at
/// the pop recognizers' own delegate calls (a touch offered, an ask, a pop begun) and read by the socket; nothing per frame.
@MainActor
enum PhoneBackFacts {
    /// The last touch offered to a pop recognizer through the frame's delegate and what it came to: "received (edge|content), not asked",
    /// "asked (edge|content): granted" or "asked (...): refused, <why>", then ", began" when the pop began. "" before the first.
    static var lastTouch = ""
    /// Touches offered to the pop recognizers through the frame's delegate (one per recognizer): a swipe that leaves it unchanged never
    /// reached a pop recognizer of ours.
    static var offers = 0

    static func row() -> [String: Any] {
        #if os(iOS)
        return PhoneBackSwipe.shared.facts()
        #else
        return PhoneBackCounts.live()
        #endif
    }
}

extension View {
    /// The system's pop, alive under the frame's own bars (PhoneBackSwipe); nothing on the Mac.
    @ViewBuilder func phoneBackSwipe() -> some View {
        #if os(iOS)
        background(PhoneBackSwipeHook().frame(width: 0, height: 0).accessibilityHidden(true))
        #else
        self
        #endif
    }

    /// The back of a screen drawn IN PLACE, not pushed (the search inside the inbox): a swipe from the leading edge (the swipes part's own
    /// `edgeGuard`) past the middle of the stack's half, or thrown past it, runs the router's Back, the same act as the screen's way-out key.
    func phoneInPlaceBack(ownBox: Bool = false) -> some View { modifier(PhoneInPlaceBack(ownBox: ownBox)) }
}

private struct PhoneInPlaceBack: ViewModifier {
    /// The side pane's own box (the opened Duo's list half, which holds the search, 23 Nov: a swipe from ITS left edge did nothing): measured
    /// here; else the stack's box.
    var ownBox = false
    @Environment(\.layoutDirection) private var direction
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var own: CGRect = .zero
    /// Unit SB1: the drag's decision at its first change (it moves the search's layer, or not), for the rest of that drag.
    @State private var follows: Bool?
    /// Unit SB1.6: the translation toward the back at the drag's first change (the minimum distance travelled), kept for that drag: the layer
    /// moves from its place by what the finger travels after it, never jumping that first distance.
    @State private var firstDx: CGFloat = 0
    /// Unit SB1: a finger is down on the drag; a touch taken away (no end seen) returns the layer (DuoPanesView's own rule).
    @GestureState private var fingerDown = false

    func body(content: Content) -> some View {
        content.simultaneousGesture(DragGesture(minimumDistance: SwipeMetrics.edgeGuard, coordinateSpace: .global)
            .updating($fingerDown) { _, down, _ in down = true }
            // UNIT SB1.1: the search's drawn layer moves with the finger from the first change toward the back from the leading edge guard
            // (today's start rule); nothing else is written on a move (PhoneSearchBack.follow, no animation)
            .onChanged { v in
                let moved = direction == .rightToLeft ? -v.translation.width : v.translation.width
                if follows == nil { follows = startsBack(v); firstDx = max(0, moved) }
                guard follows == true else { return }
                PhoneSearchBack.shared.follow((direction == .rightToLeft ? -1 : 1) * max(0, moved - firstDx), first: firstDx)
            }
            .onEnded { v in
            defer { follows = nil; firstDx = 0 }
            let motion = DuoPanesMotion.animation(reduceMotion)   // SB1.2: the frame's swap motion, nil under Reduce Motion
            let nav = PhoneRouter.shared.nav
            guard nav.searching, nav.sheet == nil, PhoneCover.stacked(nav.path).last == .inbox || nav.searchKeepsMail else { PhoneSearchBack.shared.settle(motion); return }
            let box = ownBox ? own : PhoneFrameState.shared.stackBox
            let rtl = direction == .rightToLeft
            let start = rtl ? box.maxX - v.startLocation.x : v.startLocation.x - box.minX
            let moved = rtl ? -v.translation.width : v.translation.width
            let thrown = rtl ? -v.predictedEndTranslation.width : v.predictedEndTranslation.width
            // AS APPLE MAIL'S BACK (the owner, 23 Nov; the tester's s05): a quarter of the half travelled or thrown, never half of it; from
            // anywhere on the search's half but its field (KS1-B4, PhoneInPlaceStart), never on the panes' drag grip (D1a)
            guard PhoneInPlaceStart.allows(v.startLocation, fromEdge: start, ownBox: ownBox), !DuoPaneDrag.shared.grips(v.startLocation), abs(v.translation.height) < moved, max(moved, thrown) > box.width / 4 else { PhoneSearchBack.shared.settle(motion); return }
            PhoneSwipeCut.lifted(finished: true, seconds: 0); PhoneRouter.shared.send(.back)
            PhoneSearchBack.shared.finish(far: (rtl ? -1 : 1) * box.width, motion)   // SB1.2: state first, then the layer goes on to the far edge
        })
        .onChange(of: fingerDown) { _, down in if !down { Task { @MainActor in PhoneSearchBack.shared.takenAway(DuoPanesMotion.animation(reduceMotion)) } } }
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if ownBox { own = $0 } }
    }

    /// SB1.1: the first change starts the layer's move only by today's start rule: the search in place, from the leading edge guard, more sideways
    /// than up or down, toward the back.
    private func startsBack(_ v: DragGesture.Value) -> Bool {
        let nav = PhoneRouter.shared.nav
        guard nav.searching, nav.sheet == nil, PhoneCover.stacked(nav.path).last == .inbox || nav.searchKeepsMail else { return false }
        let box = ownBox ? own : PhoneFrameState.shared.stackBox
        let rtl = direction == .rightToLeft
        let start = rtl ? box.maxX - v.startLocation.x : v.startLocation.x - box.minX
        let moved = rtl ? -v.translation.width : v.translation.width
        return PhoneInPlaceStart.allows(v.startLocation, fromEdge: start, ownBox: ownBox) && moved > 0 && abs(v.translation.height) < abs(v.translation.width) && !DuoPaneDrag.shared.grips(v.startLocation)   // D1a: never on the grip
    }
}
