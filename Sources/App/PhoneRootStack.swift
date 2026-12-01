import SwiftUI
#if os(iOS)
import UIKit
#endif

/// The iPhone's root: the frame (the phoneframe part's, PhoneRegistry.setFrame) around the arrangement the space asks for. With no arrangement
/// registered the root draws the phone stack directly, as before the root cut; with some, it reads the space it gets and draws the highest-ranked
/// arrangement that accepts it, else the stack (docs/IPHONE-CONTRACT.md "Registering without a root edit").
struct PhoneRootStack: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View { let _ = PhoneBodies.ran(.rootstack)   // unit L2.2: this body's runs (the start line's root_bodies)
        Group {
            if PhoneRegistry.arrangements.isEmpty {
                PhoneRegistry.framed(AnyView(PhoneStack()))
            } else {
                PhoneRegistry.framed(AnyView(GeometryReader { geo in
                    let chosen = PhoneRegistry.arrangement(for: geo.size)
                    if let chosen, let old = chosen.view {
                        // THE OLD FORM (a view holding its own stack), kept until every part has moved (PhoneSideStack.swift): it leaves by its own
                        // `leaving` while the root still draws it; one spring of the frame; Reduce Motion: the cut
                        ZStack { old(geo.size).transition(.asymmetric(insertion: .identity, removal: chosen.leaving)) }
                            .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: chosen.id)
                    } else {
                        // THE ONE STACK: the phone and every arrangement of the new form share one PhoneSideStack, one stack at one place
                        PhoneSideStack(arrangement: chosen?.id, side: chosen?.side?(geo.size))
                    }
                }))
            }
        }
        // THE GROUND UNDER EVERYTHING (the owner, 21 Nov 02:27): the screen on top's ground token under
        // the whole window, so no frame of the app ever shows the window's own colour (UIKit draws a window with none as black) in any scheme
        .background { PhoneRootGround() }   // ST2 (P3): the window's ground drawn by a leaf that reads the router alone (PhoneRootGround.swift)
        // THE AMBIENT VIEWS (PhoneRegistry.addAmbient: the fold's hinge reader), behind the app in every arrangement, at the root's full size;
        // clear, no touch, no accessibility; each counts itself drawn (served `ambient_drawn`)
        .background {
            ZStack {
                ForEach(Array(PhoneRegistry.ambients.enumerated()), id: \.offset) { _, v in
                    v.onAppear { PhoneRegistry.ambientAppeared(true) }.onDisappear { PhoneRegistry.ambientAppeared(false) }
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .allowsHitTesting(false).accessibilityHidden(true)
        }
        // the window the app draws in, for the socket's walk (WindowControl.activeWindow; no shared application read)
        .background { PhoneRootWindowAnchor() }
    }
}

/// The iPhone's navigation, drawn: Mailboxes is the root, and what `PhoneRouter.nav` holds is pushed on it with the system push; each pushed
/// screen is the one its part registered for the route's surface (PhoneRegistry.view), followed by the pages that screen registered
/// (PhoneStackPath.swift). This is the phone's ONE NavigationStack: no pushed screen opens its own (docs/IPHONE-CONTRACT.md section 1).
/// The composer is a page pushed like the reply (PhoneRegistry.addScreen), the palette is a sheet (its own host), the search is drawn in place inside the inbox (InboxPhoneScreen). The stack keeps each screen alive under the next, so Back
/// lands on the same scroll position. No motion is written here: the push, the pop and the sheets are the system's, which reduces itself
/// under Reduce Motion.
struct PhoneStack: View {
    private let router = PhoneRouter.shared
    private let m = AppModel.shared
    private let pace = PhoneStackPace.shared

    var body: some View {
        // Read in the body too, so a change of the routes or of any owner's pages draws the stack again. The stack is given `shown`
        // (PhoneStackPace), set by the onChange below AFTER this render pass, never the router's path read live inside it.
        let target = pace.netForm(PhoneRegistry.stackPath(PhoneCover.stacked(router.nav.path)))   // a cover on top (the reply) is drawn over, not pushed; N1.6: with the net's tokens
        // Root round 16r: `shown` is READ HERE, in the body, so a change of it (the onChange below sets it after this pass) draws the stack again. Read
        // only inside the binding's `get`, which the NavigationStack calls outside this body, it was never observed: a lone push (the inbox's first row,
        // the preview door) left the stack on the old path while the words named the new screen, until some other change redrew the body.
        // trial/root-samepass (round 16z): the stack is handed the router's NEW path in the very pass in which it changes (`target`), never `shown`,
        // which the onChange below sets only after the pass; `shown` stays only as what the system's writes are compared against (systemSet).
        let _ = (pace.resync, pace.testRedraw); let _ = (pace.routerHands, pace.netGen)   // N1.6: the net's hand too; a dropped system write (resync), the test's forced path or the router's own hand (N1.2) draws the stack again: the binding is re-read
        let _ = Self.printChangesOnTestCopy()   // round 16w: the system's own "what changed" print, to the app's log (test copy only)
        NavigationStack(path: Binding(get: { pace.hand(target) }, set: { PhoneNavTrace.drawn("root.systemSet:72", $0); pace.systemSet($0, router: router) })) {
            MailboxesPhone(waits: true) { router.showInbox() }   // L2.1: the stack's root waits until it can be seen
                .navigationDestination(for: PhoneStackItem.self) { item in
                    let _ = pace.traceBuilt(item)   // root round 16v: the kind 1 instrument (test copy only, inside traceBuilt)
                    PhoneStackDestination(item: item)
                }
                .phoneBarHidden()
                .phoneBackSwipe()   // the system's own pop alive under the frame's bars, on every pushed page (PhoneBackSwipe)
        }
        .phoneInPlaceBack()   // the search drawn in place in the inbox: its own back, the same act as its way-out key
        .transaction { if PhoneStackPace.shared.quietPush { $0.disablesAnimations = true } }   // the opening's veil alone (PhoneSideStack)
        .palettePhoneSheet()
        .overlay { if DuoLineOpenStack.onePane { DuoLineCover() } }   // unit M2: Back's ONE cover over the inbox page, one pane only
        .onChange(of: target, initial: true) { _, now in PhoneNavTrace.drawn("root.follow:84", now); pace.follow(now) }
        // The screens' own doors set `AppModel.overlay`; the router reads it, so the socket's clicks and every lane's door land here too.
        .onChange(of: m.overlay) { _, now in router.overlayHeard(now) }   // S10.2: the router's own write is not answered again
        .onChange(of: SearchPhoneModel.shared.active) { was, now in PhoneNavTrace.layer("root.searchChanged:87", was, now); router.searchChanged(active: now) }
        .onOpenURL { _ = router.open(url: $0) }
        // The Home widgets show the count of mail to answer: the feed writes it when the waiting counts move (screen 70, PhoneWidgetFeed).
        .onChange(of: m.counts.tabs.map { Int($0.waiting) }, initial: true) { _, _ in PhoneWidgetFeed.publish(m) }
    }
}

/// The frame of a pushed screen as drawn, for the socket's `measure` (root round 16h): `iphone-root.page.<surface>` for a route, `<owner>.page` for a page.
/// A destination the stack never resolved draws no mark, so the blank page of integration 14b answers "no measurement". On a clear background:
/// an identifier on the screen itself would rename the elements inside it.
private struct PhoneStackMark: View {
    let id: String
    let token: Int   // round 16x: the item's token, so two pages of one item read apart in the trace
    @State private var copy = UUID()   // this drawn copy of the page (a page's body can be drawn twice; s09)
    var body: some View {
        Color.clear.whooshAx(id)
            .onAppear {
                PhoneStackPace.shared.acknowledge(id, token: token); PhoneStackPace.shared.traceMark("appeared", id, token: token)   // round 16u
                PhoneStackReconcile.shared.appeared(id, token: token, copy: copy)   // what the stack shows, for the one-shot reconcile after a drop
                #if os(iOS)
                PhoneBackSwipe.shared.reassert()   // the system may have set its own pop delegate again with this page (PhoneBackSwipe)
                #endif
            }
            .onDisappear { PhoneStackPace.shared.traceMark("gone", id, token: token); PhoneStackReconcile.shared.gone(id, token: token, copy: copy) }
    }
}

/// One pushed item, drawn: its registered screen or page, the bar hidden, the stack's mark behind it. Round 16w: a View of its own, so the system's
/// change print (test copy only) names what made a destination draw again at a push.
private struct PhoneStackDestination: View {
    let item: PhoneStackItem

    var body: some View {
        let _ = Self.printChangesOnTestCopy()
        Group {
            switch item {
            case .route(let route, let token): PhoneRegistry.view(for: route).modifier(DuoLineOpenPage(route: route)).modifier(DuoMailColumn(route: route)).phoneBarHidden().background(PhoneStackMark(id: "iphone-root.page." + route.surfaceName, token: token))
                .onAppear { if route == .inbox { PhoneLaunchMark.inboxAppeared() } }   // the phone's launch time (`measure mac-main.launch`)
                // a held page (PhoneRegistry.holds): no back button and no swipe back while it holds
                .navigationBarBackButtonHidden(PhoneRegistry.holds(route))
            case .page(let owner, let value, let token): PhoneRegistry.pageView(owner: owner, value).phoneBarHidden().background(PhoneStackMark(id: "iphone-root.page." + owner + ".page", token: token))
            }
        }
        // the push's depth: the page's own ground with the lift shadow at its edge, a slight dim while another page stands over it
        .phonePageDepth(ground: PhoneFrameGrounds.ground(for: Self.surface(of: item)).color, onTop: !covered)
        .environment(\.phonePageGround, PhoneFrameGrounds.ground(for: Self.surface(of: item)))
        .environment(\.phonePageSurface, Self.surface(of: item))   // the page's surface, for its head (PhoneFrameState.topHead)   // a mail line in a card takes the card's ground
        // the reply's card is drawn ON the page it covers (PhoneStackCover): a back swipe takes both away together, the list under them
        .modifier(PhoneCoverHost(route: cover))
        .environment(\.phoneStackToken, item.token)   // the screen's own place on the path, for its top line (PhoneTitles.parentSurface)
        // under the stack's top: no sheet or overlay of its own (a sheet drawn once, by the top or the pane beside it)
        .environment(\.phoneOnTop, onTop)
        // DU3 (lead, m8): the top page's own laid-out box, beside the frame's content box (the stand-in against the real Duo)
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if onTop { PhoneFrameState.shared.setPage($0) } }
    }

    private var onTop: Bool { PhoneStackPace.shared.path([]).last?.token == item.token }
    /// The depth's dim only under a page that stands over this one on the path shown: a page new to the stack (not yet in `shown`) is never dimmed
    private var covered: Bool { let s = PhoneStackPace.shared.path([]); return s.firstIndex { $0.token == item.token }.map { $0 < s.count - 1 } ?? false }

    /// The cover on top of the router's path, when this page is the one it covers.
    private var cover: PhoneRoute? {
        let last = PhoneRouter.shared.nav.path.last
        return onTop && PhoneCover.isCover(last) ? last : nil
    }

    /// The surface word whose ground the page stands on: its route's, or its owner's for a page.
    private static func surface(of item: PhoneStackItem) -> String {
        switch item {
        case .route(let route, _): route.surfaceName
        case .page(let owner, _, _): owner
        }
    }
}

extension View {
    /// Root round 16w: SwiftUI's `_printChanges()` (to the app's log: on the phone rig `/tmp/wrig-app.log`), on a test copy only; nothing on a Release
    /// iPhone. Called from a body, it names the value that made that body run again.
    static func printChangesOnTestCopy() {
        #if DEBUG
        Self._printChanges()
        #endif
    }
}

/// THE PHONE'S LAUNCH TIME (the lead, 22 Nov, the seams check: `measure mac-main.launch` read NOT JUDGED on the phone, AppModel.launchMs being
/// set only by the Mac's root): process start to the inbox's first drawn frame, the turn after the inbox page appears, once per process.
/// Served under the same measure name; `firstFrameMs` is left to the Mac's root (Mac-only readers gate on it).
@MainActor
enum PhoneLaunchMark {
    static func inboxAppeared() {
        guard AppModel.shared.launchMs == nil else { return }
        LaunchClock.trace("phone-inbox-appear")
        DispatchQueue.main.async {
            guard AppModel.shared.launchMs == nil else { return }
            AppModel.shared.launchMs = LaunchClock.msSinceProcessStart()
            LaunchClock.trace("phone-inbox-first-frame")
        }
    }
}

/// The phone root's window anchor (PhoneWindowAnchor), an empty view on the Mac.
struct PhoneRootWindowAnchor: View {
    var body: some View {
        #if os(iOS)
        PhoneWindowAnchor().allowsHitTesting(false).accessibilityHidden(true)
        #else
        Color.clear
        #endif
    }
}
