import Foundation

/// Root round 16o: `fixture fail-account <accountId>` (FixtureVerbs.swift, beside `reauth`), the other direction of `fixture reauth`. The account becomes
/// the failing account, as `acc-18` is at start-up: its sync state reads "needs you to sign in again" with that error, no history, no last sync
/// (`syncStatesLocked`), and a send from it is refused in the same words (`quickSendFrom`). One account fails at a time, as at start-up: an account
/// that was failing becomes healthy. Every account whose state changed gets one `syncStateChanged` on the sync-status stream, as the real engine sends
/// one when a sign-in is refused. `fixture reset` puts `acc-18` back as the failing account (FixtureReset.swift). An unknown id is refused.
extension FixtureCore {
    public func failAccount(accountId: String) -> Bool {
        let changed: [SyncState]? = lock.withLock {
            guard fx.accounts.contains(where: { $0.id == accountId }) else { return nil }
            let before = failingAccountId
            failingAccountId = accountId
            let ids = Set([accountId] + (before.map { [$0] } ?? []))
            return syncStatesLocked().filter { ids.contains($0.accountId) }
        }
        guard let states = changed else { return false }
        let targets = lock.withLock { sinks.values.filter { $0.0 == .syncStatus }.map(\.1) }
        Self.deliver(targets.flatMap { sink in states.map { (sink, CoreEvent.syncStateChanged(state: $0)) } })
        return true
    }
}
