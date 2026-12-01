import Foundation
import SwiftUI

// The iPhone's registries (root cut, 18 Nov 2026; docs/IPHONE-CONTRACT.md "Registering without a root edit"). A part adds a screen, an
// arrangement or a settings page from ITS OWN folder's `<Folder>Registration.swift`; no part edits this file, PhoneRootStack.swift,
// PhoneRouter.swift or PhoneRoutes.swift to add one. `registerAll` below names the registration of every part of docs/lane-dag.json once,
// written up front by the root: a part fills its own file's `register()`, it never adds a line here.

/// One screen of the stack. `surface` is the `AppModel.surface` word ("iphone-<surface>"); `overlay` the `AppModel.overlay` word while it is
/// up (nil: a surface that is not an overlay, as the inbox). `view` draws it for the argument it was opened on ("" for none); `leave` runs when
/// the stack drops it (system Back, a deep link over it), so the screen forgets what it held, as its own Back does. `door` is the path of
/// socket clicks that reaches it from a `fixture reset` (the routes check, checks/iphone/run.py --routes, walks it; written on one line).
struct PhoneScreen {
    let surface: String
    let overlay: String?
    let door: [String]
    let view: @MainActor (String) -> AnyView
    let leave: @MainActor () -> Void
    /// False while the screen must not be popped (the new message while a send counts down: its Undo would go out of sight). The stack reads
    /// it before a pop by the system (the swipe back, the system's back): a held page stays, its back button and swipe are off (PhoneStack).
    var canLeave: @MainActor () -> Bool = { true }
}

/// A registered screen's words, carried by the route so the reducer stays pure (it never reads the registry).
struct PhoneScreenKey: Hashable, Sendable {
    /// The `AppModel.surface` word, "iphone-<surface>" (docs/IPHONE-CONTRACT.md "Ids").
    let surface: String
    /// The `AppModel.overlay` word while the screen is up; nil when it is a surface only.
    let overlay: String?
    /// What it was opened on; "" for none.
    let argument: String
}

/// One arrangement of the whole app for a space: the phone stack, the Duo's two panes, the upright split. The root picks, among the
/// registered ones that accept the space, the one with the highest rank; with none registered, or none accepting, it draws the stack.
struct PhoneArrangement {
    let id: String
    let rank: Int
    let accepts: @MainActor (CGSize) -> Bool
    /// THE OLD FORM: a view that holds its own stack (kept until every part has moved; PhoneSideStack.swift).
    var view: (@MainActor (CGSize) -> AnyView)? = nil
    /// THE ONE-STACK FORM (21 Nov): the side pane beside the root's one stack, for a space (PhoneSidePane).
    var side: (@MainActor (CGSize) -> PhoneSidePane)? = nil
    /// How the arrangement leaves when the space no longer asks for it (the Duo's two panes closing: the list goes to the fold); the root
    /// plays it while it still draws the arrangement. `.identity` by default.
    var leaving: AnyTransition = .identity
}

/// One page of Settings. `id` is the page word (the socket's row id is `iphone-settings.row.<id>`); `order` its place in the home list.
struct PhoneSettingsPage {
    let id: String
    let order: Int
    let view: @MainActor () -> AnyView
}

@MainActor
enum PhoneRegistry {
    private static var screens: [String: PhoneScreen] = [:]
    private static var arrangementList: [PhoneArrangement] = []
    private static var pages: [String: PhoneSettingsPage] = [:]
    private static var frameWrap: (@MainActor (AnyView) -> AnyView)?
    private static var registered = false
    /// A second registration of a word already taken: kept out, named here (the routes check, IP-root-3, prints this list).
    static var conflicts: [String] = []

    // MARK: every part, once

    /// Runs each part's registration once, in the order of docs/lane-dag.json. Parts with no Swift folder (rig, widgets, share,
    /// systemsettings, iphone-seams, duo-b-rig, duo-b-poses) register nothing in the app: they live in the extension targets or the rig.
    static func registerAll() {
        guard !registered else { return }
        registered = true
        PhoneFrameRegistration.register()        // phoneframe
        SwipesPhoneRegistration.register()       // swipes
        InboxPhoneRegistration.register()        // inbox
        MailboxesPhoneRegistration.register()    // mailboxes
        SearchPhoneRegistration.register()       // search (SearchPhone and PalettePhone)
        ThreadPhoneRegistration.register()       // openmail
        ReplyPhoneRegistration.register()        // reply
        ComposerPhoneRegistration.register()     // newmessage
        WelcomePhoneRegistration.register()      // quickstart
        LabelsPhoneRegistration.register()       // labels
        PeoplePhoneRegistration.register()       // people
        SettingsPhoneRegistration.register()     // settings
        SettingsAIPhoneRegistration.register()   // settingsai
        NoticesPhoneRegistration.register()      // notices
        LiveActivityPhoneRegistration.register() // liveactivity
        OutsidePreviewsRegistration.register()   // outsidepreviews
        IntentsPhoneRegistration.register()      // intents
        DuoColumnRegistration.register()         // duo-column
        DuoPanesRegistration.register()          // duo-panes
        DuoUprightRegistration.register()        // duo-upright
        DuoFoldRegistration.register()           // duo-fold
        DuoSplitAppRegistration.register()       // duo-splitapp
        DuoSystemRegistration.register()         // duo-b-skill
        PhoneOutsideRegistration.register()      // the root's: links from outside the app (widgets, share, notifications)
    }

    // MARK: what a part's register() calls

    /// `canLeave`: false while the screen must not be popped (PhoneScreen.canLeave); the default leaves it free.
    static func addScreen<V: View>(surface: String, overlay: String?, door: [String], leave: @escaping @MainActor () -> Void = {},
                                   canLeave: @escaping @MainActor () -> Bool = { true }, view: @escaping @MainActor (String) -> V) {
        guard screens[surface] == nil else { conflicts.append("screen " + surface); return }
        screens[surface] = PhoneScreen(surface: surface, overlay: overlay, door: door, view: { AnyView(view($0)) }, leave: leave, canLeave: canLeave)
    }

    /// THE HOLD RULE: true when `route` is a registered screen that says it must not be popped now.
    static func holds(_ route: PhoneRoute?) -> Bool {
        guard case .part(let key)? = route, let s = screens[key.surface] else { return false }
        return !s.canLeave()
    }

    static func addArrangement<V: View>(id: String, rank: Int, accepts: @escaping @MainActor (CGSize) -> Bool, leaving: AnyTransition = .identity,
                                        view: @escaping @MainActor (CGSize) -> V) {
        guard !arrangementList.contains(where: { $0.id == id }) else { conflicts.append("arrangement " + id); return }
        arrangementList.append(PhoneArrangement(id: id, rank: rank, accepts: accepts, view: { AnyView(view($0)) }, leaving: leaving))
    }

    /// THE ONE-STACK FORM: the arrangement gives a side pane beside the root's one stack (PhoneSidePane); the stack never moves in the tree.
    static func addArrangement(id: String, rank: Int, accepts: @escaping @MainActor (CGSize) -> Bool,
                               side: @escaping @MainActor (CGSize) -> PhoneSidePane) {
        guard !arrangementList.contains(where: { $0.id == id }) else { conflicts.append("arrangement " + id); return }
        arrangementList.append(PhoneArrangement(id: id, rank: rank, accepts: accepts, side: side))
    }

    /// The keys an arrangement draws of its OWN (the half fold's desk row and deck tiles, the panes part's): in that arrangement the frame's
    /// socket doors are these and only these (a door answers only for a drawn key). One source per arrangement; a second is a conflict.
    private static var drawnKeyList: [String: @MainActor () -> [PhoneKey]] = [:]
    static func addDrawnKeys(arrangement id: String, keys: @escaping @MainActor () -> [PhoneKey]) {
        guard drawnKeyList[id] == nil else { conflicts.append("drawn keys " + id); return }
        drawnKeyList[id] = keys
    }
    /// The keys `id` draws now; nil when the arrangement registered none.
    static func drawnKeys(arrangement id: String) -> [PhoneKey]? { registerAll(); return drawnKeyList[id]?() }

    /// AMBIENT VIEWS (the lead, upright-u5 on the real Duo: the hinge at 85.4 degrees, the app read no fold: the only hinge reader sat behind
    /// the two side panes, so it existed only once the half fold was chosen): views drawn behind the app in EVERY arrangement (the closed stack,
    /// two panes, the upright split, the half fold, beside another app), at the root's full size, clear, taking no touch and no accessibility.
    /// A part registers one from its registration: `PhoneRegistry.addAmbient { Color.clear.duoFoldHinge() }`. Built once, here; the root reads
    /// the list (a plain static, never observed), so an ambient view costs no redraw of the root.
    private static var ambientList: [AnyView] = []
    static func addAmbient<V: View>(_ view: @MainActor () -> V) { ambientList.append(AnyView(view())) }
    static var ambients: [AnyView] { registerAll(); return ambientList }
    /// How many ambient views are drawn now (each counts itself on appear and disappear): served `ambient_drawn` beside `ambient_views`.
    private(set) static var ambientDrawn = 0
    static func ambientAppeared(_ on: Bool) { ambientDrawn = max(0, ambientDrawn + (on ? 1 : -1)) }

    static func addSettingsPage<V: View>(id: String, order: Int, view: @escaping @MainActor () -> V) {
        guard pages[id] == nil else { conflicts.append("settings page " + id); return }
        pages[id] = PhoneSettingsPage(id: id, order: order, view: { AnyView(view()) })
    }

    /// The undo states the frame's ONE capsule shows (PhoneUndoHost.swift): each part with an act that can be undone registers its state once
    /// (the inbox's acts; the reply's send). A second call ADDS, it never displaces; the same state twice is a conflict. None registered: the
    /// frame draws no capsule.
    private(set) static var undoSources: [any PhoneUndoSource] = []
    static func setUndoSource(_ source: any PhoneUndoSource) {
        guard !undoSources.contains(where: { $0 === source }) else { conflicts.append("undo source"); return }
        undoSources.append(source)
    }
    /// The state the capsule shows now: a refusal in words first (it names an act that did not happen), else the NEWEST note, else the first
    /// registered (its capsule is down). Read in the host's body, so every source's note is observed.
    static var undoSource: (any PhoneUndoSource)? {
        if let refused = undoSources.first(where: { $0.undoFailure != nil }) { return refused }
        let noted = undoSources.compactMap { s in s.undoNote.map { (s, $0.at) } }
        return noted.max { $0.1 < $1.1 }?.0 ?? undoSources.first
    }

    /// The frame (one, the phoneframe part's): it lays the whole app in the space it gets. A second frame is a conflict.
    static func setFrame<V: View>(_ wrap: @escaping @MainActor (AnyView) -> V) {
        guard frameWrap == nil else { conflicts.append("frame"); return }
        frameWrap = { AnyView(wrap($0)) }
    }

    // MARK: what the root reads

    static func screen(surface: String) -> PhoneScreen? { registerAll(); return screens[surface] }

    /// A screen named by its overlay word, outside the four built-in routes of PhoneRoutes.swift (those the reducer opens itself).
    static func partScreen(overlay: String) -> PhoneScreen? {
        registerAll()
        return screens.values.first { $0.overlay == overlay && !PhoneRoute.builtInSurfaces.contains($0.surface) }
    }

    static var surfaces: [String] { registerAll(); return screens.keys.sorted() }

    static func view(for route: PhoneRoute) -> AnyView {
        guard let s = screen(surface: route.surfaceName) else {
            return AnyView(Color.clear.accessibilityIdentifier("iphone-root.unregistered." + route.surfaceName))
        }
        return s.view(route.argument)
    }

    static func leave(_ route: PhoneRoute) { screen(surface: route.surfaceName)?.leave() }

    static var arrangements: [PhoneArrangement] { registerAll(); return arrangementList }

    /// The arrangement for this space: the highest rank that accepts it; nil means the stack.
    static func arrangement(for space: CGSize) -> PhoneArrangement? {
        arrangements.filter { $0.accepts(space) }.max { $0.rank < $1.rank }
    }

    static func framed(_ content: AnyView) -> AnyView { registerAll(); return frameWrap.map { $0(content) } ?? content }

    static var settingsPages: [PhoneSettingsPage] { registerAll(); return pages.values.sorted { $0.order < $1.order } }

    static func settingsPageView(_ id: String) -> AnyView {
        registerAll()
        return pages[id]?.view() ?? AnyView(Color.clear.accessibilityIdentifier("iphone-settings.unregistered." + id))
    }
}

/// The test-only slowdown (docs/IPHONE-CONTRACT.md "Test-only delay"; docs/lanes/dossier-iphone-tests-b.md section 4). The launch input
/// `--rig-act-delay-ms <n>` holds an act's result back n ms, so every speed check has a broken copy that turns it red. It is read only in a
/// test copy (WHOOSH_SOCKET_DIR set, the rig's test socket): a build or a launch without the test socket never waits. The number is the
/// check's input (docs/CONSTANTS.md RIG_ACT_DELAY_MS), never typed here.
/// UNIT L1.5 and L1.6 (rounds 2 and 3): the forms `pan` (round 0's, `.gesture`), `pan-wait` (the same attachment, the list's own pan waiting
/// for it to fail), `pan-host` (one pan on the list's scroll view, the line found at its question: THE DEFAULT, every Release build), `old`, `off`.
/// UNIT L1.2 (the lead, 26 Nov): the line swipe's form for a test copy only, so a device run isolates the list's scroll in one build: the launch
/// input `--rig-line-swipe old` attaches today's simultaneous drag (the fault's control), `--rig-line-swipe off` no gesture at all; nothing
/// given, a build or a launch without the test socket: "pan" (the repair). Read once, as PhoneRigDelay is; served as `gesture`.
enum PhoneRigLineSwipe {
    static let mode: String = {
        #if os(macOS) || DEBUG   // a Release iPhone build reads no test name
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return "pan-host" }
        let args = info.arguments
        guard let i = args.firstIndex(of: "--rig-line-swipe"), i + 1 < args.count, ["old", "off", "pan", "pan-wait", "pan-host"].contains(args[i + 1]) else { return "pan-host" }
        return args[i + 1]
        #else
        return "pan-host"
        #endif
    }()
}

/// UNIT L1.4 (the lead, round 1): the line's long press for a test copy only, the second suspect of the list's scroll: `--rig-line-press off`
/// attaches no long press to a line (its tap and its named action "Show actions" stay); nothing given, a build or a launch without the test
/// socket: "on", today's long press. Read once, as PhoneRigLineSwipe is; served as `press`.
struct PhoneRigLinePress: ViewModifier {
    let action: () -> Void

    static let mode: String = {
        #if os(macOS) || DEBUG   // a Release iPhone build reads no test name
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return "on" }
        let args = info.arguments
        guard let i = args.firstIndex(of: "--rig-line-press"), i + 1 < args.count, args[i + 1] == "off" else { return "on" }
        return "off"
        #else
        return "on"
        #endif
    }()

    func body(content: Content) -> some View {
        if PhoneRigLinePress.mode == "off" { content } else { content.onLongPressGesture(perform: action) }
    }
}

enum PhoneRigDelay {
    static let ms: Int = {
        #if os(macOS) || DEBUG   // root round 15e: a Release iPhone build reads no test name and never waits
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return 0 }
        let args = info.arguments
        guard let i = args.firstIndex(of: "--rig-act-delay-ms"), i + 1 < args.count, let n = Int(args[i + 1]), n > 0 else { return 0 }
        return n
        #else
        return 0
        #endif
    }()

    /// Blocks the calling thread for the delay; nothing when the input is absent.
    static func wait() {
        guard ms > 0 else { return }
        Thread.sleep(forTimeInterval: Double(ms) / 1000)
    }
}
