import Foundation

/// The Accounts pane's sync states follow the core while the pane is on screen (A208, 19 Nov 2026): a sync that fails after the pane opened
/// (a refused token: "Needs sign-in") or recovers (after Sign in again) reaches the rows, the services list and Sign in again's button. Before,
/// `AccountsSession.states` were read only when the pane opened and after the pane's own commands, so a later failure never showed.
/// One subscription to the sync stream while the pane is shown (RepliesEvents' shape); a burst of events is one read, at the engine's own pace
/// (EMBED_NOTIFY_MS). Nothing but the event's kind crosses to the main actor; nothing is read while the pane is closed.
@MainActor
enum AccountsEvents {
    private static var subscription: UInt64?
    private static let sink = AccountsSink()
    private static var readQueued = false

    static func start() {
        guard subscription == nil else { return }
        subscription = CoreHost.shared.core.subscribe(stream: .syncStatus, sink: sink)
    }

    static func stop() {
        guard let id = subscription else { return }
        CoreHost.shared.core.unsubscribe(subscription: id)
        subscription = nil
    }

    static func readSoon() {
        guard !readQueued else { return }
        readQueued = true
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(WhooshConstants.EMBED_NOTIFY_MS))
            readQueued = false
            if subscription != nil { AccountsSession.shared.refreshStates() }
        }
    }
}

/// Receives the core's events on any thread; a sync state change asks for one read of the states.
final class AccountsSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        guard case .syncStateChanged = event else { return }
        Task { @MainActor in AccountsEvents.readSoon() }
    }
}
