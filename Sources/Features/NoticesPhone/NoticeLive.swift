#if os(iOS)
import Foundation
import UIKit
import UserNotifications

/// UNIT N1a (the lead's types page iphone-notices-r1 and his go of 29 Nov 11:48; N0: on a real phone no notice was ever posted and the badge never set,
/// no arrival router listened there). THE phone's notices, one router per core:
/// - a real phone (`startOnPhone`): the router with the engine's reads (CoreMessageLookup, CoreStateSettings, SystemFocusStatus) and this part's poster,
///   which posts to the system's centre; the test copy (NoticeRig.startIfFixture) runs THE SAME `start` with the rig's reads, its poster recording;
/// - its own subscriptions, never Spine's (shared with the Mac): the inbox (the engine's ArrivalNotice), the counts (the store's CountsChanged);
/// - the core is read on this part's queue, never on the main thread: a notice's mail, its kind, the strengths, the counts when none came yet;
/// - the badge has ONE function (`NoticeBadge.refresh(counts:)`), called at each counts landing, when the app leaves the screen, at a change of its
///   basis, and after a notice's act; a delivered notice leaves when its mail is read, done or snoozed, here or on another device;
/// - the permission is never asked out of nowhere: while it is not determined nothing is posted, and the quick start's own notify step is shown
///   once over the inbox (flag `notices.ask-shown` in the app group), whose Allow asks;
/// - the owner's phone says what it did in ui.log: numbers and code words only, never a sender, a subject or an id.
@MainActor
enum NoticeLive {
    nonisolated static let queue = DispatchQueue(label: "whoosh.notices.live", qos: .utility)
    private static var started: (router: ArrivalRouter, listener: ArrivalListener, counts: NoticeCountsSink, subscriptions: [UInt64])?
    private static var watchers: [NSObjectProtocol] = []
    private static var lastCounts: Counts?
    /// the number last set on the icon (the ui.log line is written when it changes)
    static var badgeShown: Int?
    private(set) static var posted = 0
    private(set) static var removed = 0
    private(set) static var status = "unknown"
    private static let askKey = "notices.ask-shown"

    /// The real phone's router (a non-fixture core); a fixture core is NoticeRig's.
    static func startOnPhone() {
        guard CoreHost.shared.kind != .fixture else { return }
        let core = CoreHost.shared.core
        start(core: core, lookup: CoreMessageLookup(core: core), settings: CoreStateSettings(core: core), focus: SystemFocusStatus())
    }

    /// One router per core: a second call answers the first's router.
    @discardableResult
    static func start(core: WhooshCore, lookup: MessageLookup, settings: NotificationSettings, focus: FocusStatus, seen: SeenStore = MemorySeenStore()) -> ArrivalRouter {
        if let s = started { return s.router }
        let router = ArrivalRouter(lookup: lookup, settings: settings, focus: focus, poster: NoticesPhonePoster.shared, seen: seen)
        let listener = ArrivalListener(router: router), counts = NoticeCountsSink()
        started = (router, listener, counts, [core.subscribe(stream: .inbox, sink: listener), core.subscribe(stream: .counts, sink: counts)])
        NoticeStrengths.register(); NoticeStrengths.mirror(); readStatus()
        NoticeKinds.listen(core)   // unit N1c: the outbox, sync and thread streams: a send failed, an account needs you, a draft is waiting   // unit N1b: the pane's start values, the extension's copy, the permission
        let center = NotificationCenter.default
        watchers = [center.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { _ in MainActor.assumeIsolated { badgeAgain(core: core) } },
                    center.addObserver(forName: UserDefaults.didChangeNotification, object: nil, queue: .main) { _ in MainActor.assumeIsolated { badgeAgain(core: core); NoticeStrengths.mirror() } },
                    center.addObserver(forName: UIApplication.willEnterForegroundNotification, object: nil, queue: .main) { _ in MainActor.assumeIsolated { readStatus(); NoticeStrengths.mirror() } }]
        return router
    }

    // MARK: the badge

    /// The counts the store sent: the badge from them (no engine read), then the delivered notices of mail that is read or done leave.
    static func countsLanded(_ c: Counts) {
        lastCounts = c
        NoticeBadge.refresh(counts: c)
        guard CoreHost.shared.kind != .fixture else { return }   // a test copy's recorded notices stay as the check left them
        let core = CoreHost.shared.core
        queue.async { sweep(core: core); NoticeLater.plan(core: core, counts: c) }   // unit N1c: a snoozed mail back, the morning count
    }

    /// The badge again from the last counts (the app leaves the screen, its basis changed, a notice's act). With no counts yet, one read: on this
    /// part's queue on a real phone; at once on the test copy's in-memory core.
    static func badgeAgain(core: WhooshCore) {
        if let c = lastCounts, CoreHost.shared.kind != .fixture { return NoticeBadge.refresh(counts: c) }
        if CoreHost.shared.kind == .fixture { return NoticeBadge.refresh(counts: core.counts()) }
        queue.async { let c = core.counts(); DispatchQueue.main.async { MainActor.assumeIsolated { lastCounts = c; NoticeBadge.refresh(counts: c) } } }
    }

    // MARK: the removal

    /// Off the main thread: every delivered notice whose mail is read, archived, snoozed or gone leaves the Lock Screen and the list.
    nonisolated static func sweep(core: WhooshCore) {
        UNUserNotificationCenter.current().getDeliveredNotifications { list in
            let gone = list.map(\.request.identifier).filter { id in
                guard let m = core.message(messageId: id) else { return true }
                return m.read || m.archived || core.state(path: "message/\(id)/snoozed") == "true"
            }
            guard !gone.isEmpty else { return }
            UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: gone)
            DispatchQueue.main.async { MainActor.assumeIsolated { removed &+= gone.count; PhoneActLog.searchRest("ui: notice removed n=\(gone.count)") } }
        }
    }

    // MARK: a notice

    /// What a notice needs from the core, read on this part's queue: the mail's thread, preview and code, its kind, the strengths, and the
    /// permission's status (the test copy posts to its recorder whatever the status).
    nonisolated static func reads(_ n: LocalNotification, then: @escaping @Sendable (NoticeReads) -> Void) {
        let core = CoreHost.shared.core
        let message = core.message(messageId: n.id)
        let kind = core.notchKind(messageId: n.id), alerts = core.notchAlerts()
        let found = NoticeReads(threadId: message?.threadId ?? "", preview: message?.preview ?? "", loginCode: message?.loginCode, kind: kind, alerts: alerts, status: "")
        guard CoreHost.shared.kind != .fixture else { return then(found.with(status: "test")) }
        UNUserNotificationCenter.current().getNotificationSettings { s in then(found.with(status: word(s.authorizationStatus))) }
    }

    nonisolated static func word(_ s: UNAuthorizationStatus) -> String {
        switch s {
        case .authorized: return "authorized"
        case .denied: return "denied"
        case .provisional: return "provisional"
        case .ephemeral: return "ephemeral"
        default: return "not-determined"
        }
    }

    /// On the main thread, with the reads in hand: the plan (pure) and its delivery. Not determined: nothing posted, the ask shown once. The Focus
    /// cap: a notice the router decided quiet (`level` passive) takes at most the badge-only strength for its kind.
    static func decide(_ n: LocalNotification, _ r: NoticeReads) {
        status = r.status
        if r.status == "not-determined" { return askOnce() }
        if r.status == "denied" { return }
        let phone = NoticeStrengths.alerts(base: r.alerts)   // unit N1b: the phone's own strengths (the iPhone's Settings), never the Mac's
        let style = notchAlertStyle(alerts: phone, kind: r.kind)
        let quiet = n.level == .passive && (style == .line || style == .card || style == .opened)
        let alerts = quiet ? notchAlertsWith(alerts: phone, kind: r.kind, style: .light) : phone
        let info = ArrivalInfo(messageId: n.id, accountId: n.accountId, senderName: n.title, subject: n.body, loginCode: r.loginCode)
        NoticeStrengths.mirror()
        guard let plan = NoticePlanner.make(info, kind: r.kind, alerts: alerts, icon: NoticeSettings.icon, threadId: r.threadId, preview: r.preview) else { return }
        NoticeSystem.deliver(plan)
    }

    /// After a plan was delivered (posted or recorded): the count and the ui.log line.
    static func delivered(_ plan: NoticePlan) {
        posted &+= 1
        PhoneActLog.searchRest("ui: notice posted kind=\(plan.kind) weight=\(plan.weight.rawValue) auth=\(status)")
    }

    // MARK: the permission's follow-up

    /// unit N1b: the permission's status, read at the start and at each return to the screen (the app's Notifications line says Off when denied).
    static func readStatus() {
        guard CoreHost.shared.kind != .fixture else { return }
        UNUserNotificationCenter.current().getNotificationSettings { s in
            let w = word(s.authorizationStatus)
            DispatchQueue.main.async { MainActor.assumeIsolated { status = w } }
        }
    }

    /// The first notice with the permission not determined: the quick start's notify step alone (8a, WelcomeNotifyStage with Not now and Allow),
    /// over the inbox, once; its Allow asks the system (WelcomeNotifications.request). Never shown over the quick start itself.
    static func askOnce() {
        let store = UserDefaults(suiteName: NoticeShared.suite) ?? .standard
        let m = AppModel.shared
        let shown = !store.bool(forKey: askKey) && m.surface != WelcomePhoneFeature.surface
        if shown {
            store.set(true, forKey: askKey)
            WelcomePhoneFlow.shared.showAgain(m)
            WelcomePhoneFlow.shared.go(.notify)
            WelcomePhoneFlow.shared.aloneAsk = true   // one screen: Back, Not now and Allow each return him (WelcomePhoneFlow.back, finish)
        }
        PhoneActLog.searchRest("ui: notice ask shown=\(shown ? 1 : 0) status=\(status)")
    }

    /// `iphone-notices.live`: what the router did since launch (a test copy serves it; the owner's phone writes ui.log instead).
    static func rows() -> [ControlRow] {
        [["ax": "iphone-notices.live", "started": started != nil, "poster": CoreHost.shared.kind == .fixture ? "recording" : "system", "posted": posted,
          "removed": removed, "badge": badgeShown ?? -1, "status": status, "asked": (UserDefaults(suiteName: NoticeShared.suite) ?? .standard).bool(forKey: askKey)]]
    }
}

/// What `NoticeLive.reads` read for one notice, carried to the main thread.
struct NoticeReads: Sendable {
    let threadId: String
    let preview: String
    let loginCode: String?
    let kind: NotchKind
    let alerts: NotchAlerts
    let status: String

    func with(status s: String) -> NoticeReads {
        NoticeReads(threadId: threadId, preview: preview, loginCode: loginCode, kind: kind, alerts: alerts, status: s)
    }
}

/// The counts stream, to the main thread.
final class NoticeCountsSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        guard case .countsChanged(let c) = event else { return }
        DispatchQueue.main.async { MainActor.assumeIsolated { NoticeLive.countsLanded(c) } }
    }
}
#endif
