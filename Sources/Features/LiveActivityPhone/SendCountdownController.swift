#if os(iOS)
import ActivityKit
import Foundation

/// Starts and ends the send's Live Activity (screen 69). It listens to the core's outbox stream, the one source every send reaches (the
/// composer, a thread's quick reply, a scheduled send), so no other part is edited to start it:
///   an entry in its undo window starts ONE activity for that entry (a second event for the same entry updates it);
///   an entry that is cancelled, sending, sent or failed ends it at once; the window's end ends it too, if no event came first.
/// Undo (the activity's button, the extension's intent) arrives as a notification in this process and cancels the same entry the
/// in-app Undo cancels; the end then follows the cancel's own outbox event.
@MainActor
final class SendCountdownController {
    static let shared = SendCountdownController()

    /// outbox id -> the system's activity id. Only the id (a String) is kept: an `Activity` is not Sendable, and its async `update` and `end` run off
    /// the main actor, so each of those calls looks its activity up by id INSIDE a nonisolated function and the activity never crosses an isolation.
    private var live: [String: String] = [:]
    private var enders: [String: Task<Void, Never>] = [:]
    private var started = false
    private let sink = SendCountdownSink()

    /// Subscribes once. Called by the registration, a turn after the router started.
    func start(_ model: AppModel) {
        guard !started else { return }
        started = true
        _ = model.core.subscribe(stream: .outbox, sink: sink)
        NotificationCenter.default.addObserver(forName: Notification.Name(SendCountdownSignal.undo), object: nil, queue: .main) { note in
            guard let id = note.userInfo?[SendCountdownSignal.outboxKey] as? String else { return }
            MainActor.assumeIsolated { SendCountdownController.shared.undo(id) }
        }
        // Root round 16m (R10): `fixture reset` ends every activity this controller holds; the reset emptied the outbox, so no event will end them.
        // queue nil: the block runs on the posting thread at once (the main actor), before the next socket command, as PhoneRouter's does.
        NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { SendCountdownController.shared.fixtureReset() }
        }
    }

    /// Ends each held activity and its timer: what `fixture reset` leaves behind (R10, checks/iphone/lib/partreset.py).
    func fixtureReset() {
        for id in live.keys.sorted() { end(id) }
        for (_, task) in enders { task.cancel() }
        enders.removeAll()
    }

    /// The activities this controller holds, by outbox id (a probe and the rows read the system's own list, not this).
    var heldIds: [String] { live.keys.sorted() }

    func handle(_ event: CoreEvent) {
        switch event {
        case .outboxTick(let entry): apply(entry)
        case .sendCompleted(let id, _): end(id)
        default: break
        }
    }

    private func apply(_ entry: OutboxEntry) {
        let now = Date()
        switch entry.state {
        case .undoable(let until):
            let nowMs = Int64(AppModel.shared.host.clock.nowMs())
            guard let state = SendCountdownState.undo(entry, untilMs: until, nowMs: nowMs, now: now) else { end(entry.id); return }
            show(entry.id, state)
            arm(entry.id, after: state.endsAt.timeIntervalSince(now))
        case .waitingForNetwork, .late:
            show(entry.id, SendCountdownState.waiting(entry, now: now))
        default:
            end(entry.id)
        }
    }

    private func show(_ id: String, _ state: SendCountdownAttributes.ContentState) {
        let content = ActivityContent(state: state, staleDate: state.phase == .undo ? state.endsAt : nil)
        if let activityId = live[id] {
            Task { await Self.update(activityId: activityId, content: content) }
            return
        }
        guard ActivityAuthorizationInfo().areActivitiesEnabled else { return }
        do {
            let activity = try Activity<SendCountdownAttributes>.request(attributes: SendCountdownAttributes(outboxId: id), content: content, pushType: nil)
            live[id] = activity.id
        } catch {
            live[id] = nil
        }
    }

    /// The window's end ends the activity if the outbox said nothing first (a little after, so the event wins when it comes).
    private func arm(_ id: String, after seconds: TimeInterval) {
        enders[id]?.cancel()
        enders[id] = Task { [weak self] in
            try? await Task.sleep(for: .seconds(max(0, seconds) + SendCountdownController.graceSeconds))
            guard !Task.isCancelled else { return }
            self?.end(id)
        }
    }

    /// Ends the activity of one entry at once. Idempotent: a second call finds nothing.
    func end(_ id: String) {
        enders[id]?.cancel()
        enders[id] = nil
        guard let activityId = live.removeValue(forKey: id) else { return }
        Task { await Self.finish(activityId: activityId) }
    }

    /// Runs on the global executor (nonisolated): the activity is found and used here, and only Sendable values (a String, the content) come in.
    private nonisolated static func update(activityId: String, content: ActivityContent<SendCountdownAttributes.ContentState>) async {
        guard let activity = Activity<SendCountdownAttributes>.activities.first(where: { $0.id == activityId }) else { return }
        await activity.update(content)
    }

    private nonisolated static func finish(activityId: String) async {
        guard let activity = Activity<SendCountdownAttributes>.activities.first(where: { $0.id == activityId }) else { return }
        await activity.end(nil, dismissalPolicy: .immediate)
    }

    /// Undo from the activity: the in-app Undo when the composer holds this send (it also puts the text back in the field), else the core's cancel.
    func undo(_ id: String) {
        let model = AppModel.shared
        let viaComposer = ComposerModel.shared.outboxId == id && Registrations.click(ComposerPhoneIds.undoCancel)?(model) == true
        if !viaComposer { _ = try? model.core.run(command: .cancelSend(outboxId: id)) }
        end(id)
    }

    /// Seconds past the window's end before the controller ends an activity itself: the ledger's NOTCH_UNDO_EXPIRY_GRACE_MS, the same grace
    /// the notch gives the window's end (the outbox's own event wins when it comes inside it).
    private static let graceSeconds = TimeInterval(WhooshConstants.NOTCH_UNDO_EXPIRY_GRACE_MS) / 1000
}

/// Receives the outbox stream on any thread and hands each event to the controller on the main actor. It holds no state, so it is Sendable
/// as written: it reaches the controller through `shared`, which is main-actor isolated, never through a stored reference.
final class SendCountdownSink: EventSink, Sendable {
    func onEvent(event: CoreEvent) {
        switch event {
        case .outboxTick, .sendCompleted: break
        default: return
        }
        if Thread.isMainThread {
            MainActor.assumeIsolated { SendCountdownController.shared.handle(event) }
        } else {
            Task { @MainActor in SendCountdownController.shared.handle(event) }
        }
    }
}
#endif
