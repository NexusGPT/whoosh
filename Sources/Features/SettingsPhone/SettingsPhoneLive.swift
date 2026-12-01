import Foundation

/// Keeps the accounts screens (53 and 54) true while they are open: the core's sync-status events re-read the accounts and their sync states
/// (`AccountsSession.reload`) once per burst, never once per event (the same window the list uses, LIST_REFRESH_COALESCE_MS). One subscription
/// serves every page that is shown: the first to appear subscribes, the last to disappear unsubscribes. No timer, no polling: the event is the trigger.
@MainActor
final class SettingsPhoneLive {
    static let shared = SettingsPhoneLive()

    private let sink = LiveSink()
    private var subscription: UInt64?
    private var shown = 0
    private var pending: Task<Void, Never>?
    /// Re-reads done so far (the probe serves it, so a check can see a burst cost one).
    private(set) var rereads = 0

    init() { sink.owner = self }

    func begin() {
        shown += 1
        guard subscription == nil else { return }
        subscription = CoreHost.shared.core.subscribe(stream: .syncStatus, sink: sink)
    }

    func end() {
        shown = max(0, shown - 1)
        guard shown == 0, let s = subscription else { return }
        CoreHost.shared.core.unsubscribe(subscription: s)
        subscription = nil
        pending?.cancel(); pending = nil
    }

    /// An event arrived (main actor): the first of a quiet period opens a window, the others inside it add nothing.
    func note() {
        guard pending == nil, shown > 0 else { return }
        pending = Task { @MainActor [weak self] in
            try? await Task.sleep(for: .milliseconds(CoreChanges.coalesceMs))
            guard !Task.isCancelled, let self else { return }
            self.pending = nil
            self.rereads += 1
            AccountsSession.shared.reload()
        }
    }
}

/// Receives the core's events on any thread and hands them to `SettingsPhoneLive` on the main actor.
final class LiveSink: EventSink, @unchecked Sendable {
    weak var owner: SettingsPhoneLive?

    func onEvent(event: CoreEvent) {
        guard case .syncStateChanged = event else { return }
        if Thread.isMainThread {
            MainActor.assumeIsolated { owner?.note() }
        } else {
            Task { @MainActor [weak owner] in owner?.note() }
        }
    }
}
