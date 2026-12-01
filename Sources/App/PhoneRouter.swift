import Foundation
import Observation

/// Holds the iPhone's `PhoneNav` and keeps it, `AppModel.overlay`/`surface` and the screens' own states saying the same thing.
/// Every door (a row tap, the Mailboxes rows, the bar's Compose, the notification's tap, the socket's clicks) ends in `send`.
/// The reducer is `PhoneNavReducer` (PhoneRoutes.swift); this class adds only the writes the reducer must not make (a pure value
/// cannot touch `AppModel`). It does no work of its own on a tap: one reduce, two string compares.
@MainActor @Observable
final class PhoneRouter {
    static let shared = PhoneRouter()

    private(set) var nav = PhoneNav()
    private static let searchWord = "iphone-search"
    @ObservationIgnored private var resetToken: NSObjectProtocol?
    @ObservationIgnored private var heard: String?? = .none   // unit S10.2: the overlay the router stood on after its own last send

    private var app: AppModel { .shared }

    private init() {
        #if os(iOS)
        PushClientRig.startForPhone()   // the test copy's arrival router with the recording poster (J7.1 lock-screen rows); nothing on a real phone
        #endif
        PhoneRegistry.registerAll()     // every part's screens, arrangements and settings pages (PhoneRegistry.swift), once
        // `fixture reset` puts the view state back (FixtureEvents.reset clears overlay and surface itself); the stack follows it.
        // queue nil: the block runs on the posting thread, at once. `queue: .main` queued it for a later turn of the run loop, so the doors a check clicks right after
        // `fixture reset` (back, Settings, the Sync row) could land first and the late reset then popped the stack to Mailboxes (phone8: phone-shots sync-broken/light, the
        // screen `iphone-mailboxes` with the state naming `iphone-settings`; the same state passed in dark). FixtureEvents posts on the main actor, so assumeIsolated holds.
        // THE PHONE ONLY (the Mac shell check, 15 cases not judged on every hidden Mac copy): on a Mac copy that once read the router, a reset wrote
        // the phone stack's word over the Mac's `mac-main`
        #if os(iOS)
        resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated {
                let r = PhoneRouter.shared
                r.send(.reset)
                // `FixtureEvents.reset` has just written overlay nil and surface `mac-main`; `send` returns early when the stack did not move (a reset on the inbox), so the
                // words the socket reads stayed `mac-main` while the screen showed the inbox (phone5: J7.1 `surface=mac-main`, phone-shots `iphone-inbox/list/light`). The stack is the truth.
                if r.app.overlay != r.nav.overlayName { r.app.overlay = r.nav.overlayName }
                PhoneNavTrace.surface("router.reset:37", r.app.surface, r.nav.surfaceName); if r.app.surface != r.nav.surfaceName { r.app.surface = r.nav.surfaceName }
            }
        }
        #endif
    }

    // MARK: the one entry

    func send(_ action: PhoneNavAction) {
        var next = nav; PhoneNavReducer.reduce(&next, action)
        guard next != nav else { return }   // unit S10.1: a change of nothing begins no act and writes no `nav` (an equal write told every reader)
        PhoneActLog.actBegan(action, from: nav.surfaceName)   // unit U1: timed from the call to the end of its main turn
        #if os(iOS)
        let began = CFAbsoluteTimeGetCurrent(), k = PhoneActLog.actsPending - 1; defer { PhoneActLog.actSettled(began, k) }   // unit P1.2: own=
        #endif
        if PhoneRigDelay.ms > 0 { PhoneRigDelay.wait() }   // the test-only delay (PhoneRigDelay): a step that moves the stack waits first
        let before = nav
        nav = next
        settle(from: before, by: action); heard = .some(app.overlay)   // S10.2: the overlay this send leaves, not answered again
    }

    /// What the reducer cannot do: tell the socket's view state and the screens that a screen left or arrived.
    private func settle(from before: PhoneNav, by action: PhoneNavAction) {
        // A step that marks the search closed (system Back from the inbox, Mailboxes, Back, a notification's deep link) also closes the search itself:
        // else the inbox draws it again on the way back. First, so the surface and overlay written below are this step's own (hid-search round 14 finding).
        PhoneNavTrace.router("router.settle:62", nav); if before.searching, !nav.searching, SearchPhoneModel.shared.active { _ = SearchPhoneModel.shared.close() }
        DuoLineOpenStack.moved(before, nav, by: action); for route in before.path where !nav.path.contains(route) { leave(route) }   // M2: before the leaves
        if app.overlay != nav.overlayName { app.overlay = nav.overlayName }
        if nav.sheet == nil, before.path != nav.path || before.searching != nav.searching || before.sheet != nil {
            PhoneNavTrace.surface("router.settle:66", app.surface, nav.surfaceName); if app.surface != nav.surfaceName { app.surface = nav.surfaceName }; PhoneSwipeOwner.shared.arrived(nav.surfaceName)   // KS1-B: the held keys reached
        }
        // N1.2 (unit N1 round 2): THE STACK IS HANDED THE NEW PATH IN THIS SETTLE'S OWN TURN, never only through the root's onChange of `target`: in the
        // lead's session s122 (8 walks of 14) that onChange did not run after a settle made inside the root's own onChange of the overlay, and the drawn
        // stack kept the inbox with its search. The pace takes it once (`shown`) and counts it; the root's body reads the count, so the stack is drawn
        // again with this path; the root's later onChange finds the path shown and drops it (no second move). A path the system wrote is shown already.
        #if os(iOS)
        if before.path != nav.path, !Self.isSystemWrite(action) { PhoneStackPace.shared.routerSettled(PhoneRegistry.stackPath(PhoneCover.stacked(nav.path))) }
        #endif
    }

    /// The system's own move of the stack (PhoneStackPace.systemSet -> pathChanged): the pace shows that path already.
    private static func isSystemWrite(_ action: PhoneNavAction) -> Bool {
        if case .pathChanged = action { return true }
        return false
    }

    /// A screen the stack dropped (system Back, a deep link over it) forgets what it held, as its own Back does.
    /// Each screen's own `leave` is registered with it (its part's `<Folder>Registration.swift`).
    private func leave(_ route: PhoneRoute) { PhoneRegistry.leave(route) }

    // MARK: the doors the views call

    /// A tap on the inbox row at `index`: the thread's own door (it freezes the message and sets the overlay), then the push at once.
    @discardableResult
    func openThread(row index: Int) -> Bool {
        guard ThreadPhoneState.shared.open(row: index, in: app) else { return false }
        send(.overlayChanged(ThreadPhoneState.overlayId, focused: ThreadPhoneState.shared.target(app)))
        return true
    }

    func openSettings() { send(.openSettings); SettingsPhoneState.shared.path = [] }

    func openLabelsContacts() { LabelsContactsPhoneState.shared.openList(in: app); send(.openLabelsContacts) }

    func compose() { ComposerPhoneFeature.compose(app); _ = openPart(ComposerPhoneIds.surface) }

    func reply(messageId: String) { ComposerPhoneFeature.reply(app, messageId: messageId); _ = openPart(ComposerPhoneIds.surface) }

    func openSearch() { SearchPhoneModel.shared.open(); send(searchOpening) }
    /// Two panes keep the mail on the right while the search opens (the owner's O3, 23 Nov); one pane cuts the stack to the inbox as before.
    private var searchOpening: PhoneNavAction { PhonePanes.twoDrawn ? .openSearchKeepingThread : .openSearch }   // the list hidden: one pane, the stack

    /// A registered screen (PhoneRegistry.addScreen) opened by its surface word, with the argument it shows. False for a word no part
    /// registered and for the four built-in routes, which have their own doors above.
    @discardableResult
    func openPart(_ surface: String, argument: String = "") -> Bool {
        guard !PhoneRoute.builtInSurfaces.contains(surface), let s = PhoneRegistry.screen(surface: surface) else { return false }
        send(.openPart(PhoneScreenKey(surface: s.surface, overlay: s.overlay, argument: argument)))
        return true
    }

    /// On the two panes Mailboxes takes the side pane (PhonePanes.sideMailboxes) and the stack keeps its path, the open mail at the right; the
    /// inbox again gives the list back to the side pane, the path kept when it holds the inbox. One screen: as ever.
    func showInbox() {
        if onPanes, PhonePanes.sideSurface() == "iphone-mailboxes" {
            _ = PhonePanes.sideMailboxes(false)
            if nav.path.contains(.inbox) { return }
        }
        send(.showInbox)
    }
    /// THE WAY UP ONE LEVEL ON THE OPENED DUO IS A DRAWN KEY (docs/DESIGN.md, the lead, 24 Nov): the list pane's Mailboxes key beside a mail
    /// closes the mail only, as the system's back does: the list takes the right half, Mailboxes the left (PhonePanes.levelAbove).
    func showMailboxes() {
        if PhonePanes.twoDrawn, nav.sheet == nil, !nav.searching, nav.top?.isThread == true { send(.back); return }
        if onPanes, PhonePanes.sideMailboxes(true) { return }
        send(.showMailboxes)
    }
    private var onPanes: Bool { PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.twoPanes }

    /// A notification's tap, or a `whoosh://message/<id>` link: the thread opens over the inbox. The message is made the focused row first
    /// (on the tab that holds it), so the thread screen, which reads the focused row, shows this message and no other.
    @discardableResult
    func notificationTapped(messageId: String) -> Bool {
        guard !messageId.isEmpty else { return false }
        ThreadPhoneState.shared.dismissed()
        if !app.rows.contains(where: { $0.messageId == messageId }) {
            #if os(iOS)
            app.refreshNow()   // unit A2.1: this caller needs the landing
            #else
            app.refresh()
            #endif
            if !app.rows.contains(where: { $0.messageId == messageId }),
               let tab = app.tabIds.first(where: { t in app.core.inbox(query: InboxQuery(tabId: t, accountId: nil, labelId: nil)).contains { $0.messageId == messageId } }) {
                #if os(iOS)
                app.tab = tab; app.accountFilter = nil; app.refreshNow()   // unit A2.1: this caller needs the landing
                #else
                app.tab = tab; app.accountFilter = nil; app.refresh()
                #endif
            }
        }
        guard app.rows.contains(where: { $0.messageId == messageId }) else { return false }
        app.focus(messageId: messageId)
        send(.deepLinkThread(messageId))
        return true
    }

    @discardableResult
    func open(url: URL) -> Bool {
        // every link of the app's scheme is registered (PhoneLinks.swift; message, search and share in PhoneOutsideRegistration.swift)
        let handler = PhoneRegistry.link(url)
        let answered = handler?(url) ?? false
        PhoneLinkLog.record(url, registered: handler != nil, answered: answered)   // a test copy only: what the app received (round 9)
        return answered
    }

    // MARK: what the views report

    /// The inbox's controls answer (Select, Filter, Compose, Search): no sheet over it, and the inbox is the top screen, or, in two panes, it is
    /// drawn on the left while the mail it opened is the stack's top on the right (duo-panes helper's finding, 20 Nov).
    var onInbox: Bool { nav.sheet == nil && (nav.top == .inbox || Self.inboxOnTheLeft(nav, arrangement: PhoneFrameState.shared.context.arrangement)) }

    /// Two panes, a thread on top, the inbox right under it: the left pane draws the inbox (with anything else on top, a reply or a pushed page,
    /// the left pane holds the mail or the stack's own screen, and the inbox's controls refuse as before).
    nonisolated static func inboxOnTheLeft(_ nav: PhoneNav, arrangement: String) -> Bool {
        guard arrangement == PhoneArrangementRule.twoPanes, case .thread? = nav.top, nav.path.count >= 2 else { return false }
        return nav.path[nav.path.count - 2] == .inbox
    }
    /// Mailboxes is the top screen (the root, where its Settings and Labels rows are drawn).
    var onMailboxes: Bool { nav.sheet == nil && nav.path.isEmpty }

    /// Unit S10.2: the root's onChange of the overlay: the value the router's own send left is not answered; any other reaches overlayChanged.
    func overlayHeard(_ now: String?) { if heard == .some(now) { heard = .none } else { overlayChanged() } }

    /// `AppModel.overlay` changed (a screen's own door, the socket).
    func overlayChanged() {
        // The palette's Search command names the search by this word; the search is not an overlay but the inbox's own state, so open it.
        if app.overlay == Self.searchWord { openSearch(); return }
        // A registered screen's own door names it by its overlay word; it opens with no argument (a door that needs one calls openPart).
        if let word = app.overlay, let s = PhoneRegistry.partScreen(overlay: word) {
            if case .part(let top)? = nav.path.last, top.surface == s.surface { return }
            send(.openPart(PhoneScreenKey(surface: s.surface, overlay: s.overlay, argument: "")))
            return
        }
        if PhoneThreadInPlace.keepsTheMail(app, nav) { return }   // a nil never takes the right half's mail away (s07, s09)
        send(.overlayChanged(app.overlay, focused: app.focusedMessageId))
    }

    /// The in-place search opened or closed by its own model (the socket's `iphone-search.open`, its close).
    /// The view's `onChange` of the search model's `active` reaches the router a turn AFTER the door that opened the search. A value the router already holds is dropped:
    /// `.openSearch` trims the stack to the inbox, so a late one popped the Settings a second door had just pushed over the open search (phone7: Search door, then Settings
    /// door, the palette's close showed `iphone-search`).
    func searchChanged(active: Bool) {
        guard active != nav.searching else { return }
        send(active ? searchOpening : .closeSearch)
    }

    /// The system moved the stack (a swipe back).
    func pathChanged(_ path: [PhoneRoute]) { send(.pathChanged(path)) }

}

/// `whoosh://message/<id>`: the Mac's link scheme (MacShellLinks.scheme). The id is everything after the last slash.
enum PhoneDeepLink {
    static func messageId(_ url: URL) -> String? {
        guard url.scheme == "whoosh", url.host == "message" else { return nil }
        let id = url.pathComponents.filter { $0 != "/" }.first ?? ""
        return id.isEmpty ? nil : id
    }
}
