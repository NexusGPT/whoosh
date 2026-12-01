import Foundation

/// A folder's sync reports by event (`CoreEvent::ReplySourceProgress` on the sync stream): while Sources is on screen the pane listens, and each
/// event re-reads `reply/sources` only. No timer, no polling; the subscription ends when the pane leaves (the speed rule: free what is not shown).
@MainActor
enum RepliesEvents {
    private static var subscription: UInt64?
    private static let sink = RepliesSink()

    static func start() {
        guard subscription == nil else { return }
        subscription = RepliesStore.shared.core.subscribe(stream: .syncStatus, sink: sink)
    }

    static func stop() {
        guard let id = subscription else { return }
        RepliesStore.shared.core.unsubscribe(subscription: id)
        subscription = nil
    }

    private static var reloadQueued = false
    /// One read for a burst of events (a sync sends a state change per step): the first event queues it, the rest join it. The wait is the
    /// engine's own pace for progress reports (EMBED_NOTIFY_MS), so the pane never reads more often than the engine reports.
    static func reloadSoon() {
        guard !reloadQueued else { return }
        reloadQueued = true
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(WhooshConstants.EMBED_NOTIFY_MS))
            reloadQueued = false
            if subscription != nil { RepliesStore.shared.reloadSources() }
        }
    }
}

/// Receives the core's events on any thread. A source's progress re-reads the sources at once. An account's sync state re-reads them too, a
/// moment later and once per burst (17 Nov 2026): the folders of a new account are written by its sync's folder listing with NO progress event
/// (engine replies.rs `register_folders`), so a pane already on screen kept "No mail account yet" after the account was added, until it was
/// opened again (the owner on main65). Nothing but the event's kind crosses to the main actor.
final class RepliesSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        if case .syncStateChanged = event {
            Task { @MainActor in RepliesEvents.reloadSoon() }
            return
        }
        guard case .replySourceProgress = event else { return }
        if Thread.isMainThread {
            MainActor.assumeIsolated { RepliesStore.shared.reloadSources() }
        } else {
            Task { @MainActor in RepliesStore.shared.reloadSources() }
        }
    }
}
