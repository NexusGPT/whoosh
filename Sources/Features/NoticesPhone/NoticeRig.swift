import Foundation

/// The phone test copy's notice side: an arrival router of its own with this part's poster, the doors a check clicks to bring a mail of each kind, and the
/// acts on a recorded notice. It starts only on the fixture core; on a real phone nothing here runs (`startIfFixture` returns at once).
/// The sample mail is all Primary, so a mail of another kind is first filed under its tab, as the notch's rig does (FixtureCore.fileForRig).
@MainActor
enum NoticeRig {
    private static var started: (router: ArrivalRouter, listener: ArrivalListener, subscription: UInt64)?
    private static var resetToken: NSObjectProtocol?

    /// kind word (notchKindWord), fixture mail, the tab it is filed under first (nil: its own facts decide: Primary, or the sign-in code it carries).
    static let samples: [(kind: String, messageId: String, tab: String?)] = [
        ("vip", "msg-01", "vips"), ("needs_reply", "msg-07", "needs-reply"), ("primary", "msg-08", nil),
        ("updates", "msg-04", "updates"), ("promotions", "msg-13", "promotions"), ("sign_in_codes", "msg-09", nil)]

    static func startIfFixture() {
        guard started == nil, CoreHost.shared.kind == .fixture else { return }
        let core = CoreHost.shared.core
        let seen = RigSeenStore()
        #if os(iOS)
        let router = NoticeLive.start(core: core, lookup: RigMessageLookup(core: core), settings: RigNotificationSettings(), focus: RigFocus(), seen: seen)   // unit N1a: the router shipped
        started = (router, ArrivalListener(router: router), 0)   // NoticeLive holds the subscriptions; this part keeps the router for its doors
        #else
        let router = ArrivalRouter(lookup: RigMessageLookup(core: core), settings: RigNotificationSettings(), focus: RigFocus(),
                                   poster: NoticesPhonePoster.shared, seen: seen)
        let listener = ArrivalListener(router: router)
        started = (router, listener, core.subscribe(stream: .inbox, sink: listener))
        #endif
        resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { NoticeRecorder.shared.clear(); seen.clear(); NoticeSettings.reset() }
        }
    }

    /// A mail of this kind arrives: through the router, as an engine's arrival notice does.
    static func arrive(kind: String) -> Bool {
        guard let sample = samples.first(where: { $0.kind == kind }), let router = started?.router else { return false }
        if let tab = sample.tab, let fixture = CoreHost.shared.fixture { fixture.fileForRig(messageId: sample.messageId, tab: tab) }
        return router.handle(messageId: sample.messageId) != .unknownMessage
    }

    /// An act on the recorded notice at this place. Reply opens the field on the notice (screen 68); the others run at once, as the real act does.
    static func act(_ action: String, notice index: Int, _ m: AppModel) -> Bool {
        let all = NoticeRecorder.shared.all
        guard index < all.count else { return false }
        let plan = all[index].plan
        if action == NoticeIDs.reply {
            NoticeRecorder.shared.openReply(notice: index)
            return true
        }
        let outcome = NoticeActionRunner.run(action, messageId: plan.messageId, accountId: plan.accountId, threadId: plan.threadId,
                                             code: plan.copyCode, text: nil, in: m)
        if case .refused = outcome { return false }
        return true
    }

    /// Send on the notice's reply field with the words typed into it.
    static func sendReply(_ m: AppModel) -> Bool {
        let all = NoticeRecorder.shared.all
        guard let field = NoticeRecorder.shared.reply, field.notice < all.count else { return false }
        let plan = all[field.notice].plan
        let outcome = NoticeActionRunner.run(NoticeIDs.reply, messageId: plan.messageId, accountId: plan.accountId, threadId: plan.threadId,
                                             code: nil, text: field.text, in: m)
        NoticeRecorder.shared.closeReply()
        if case .replied = outcome { return true }
        return false
    }
}
