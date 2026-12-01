import Foundation

/// Root round 16g: `fixture send-retry-at <ms>` (FixtureVerbs.swift, beside `send-refuse-field`). The next send the test engine refuses (a `fail-next`
/// send, or `fixture server-refuse` on a due send) is one the engine will try again: `outbox/<id>/send_state` answers state "retrying" and
/// `next_try_ms` the given time, as the real engine serves a send whose connection broke (core/crates/engine/src/outbox_tick.rs `send_state`). The card
/// reads it there (ThreadCardsModel.retryAt) and draws "Whoosh tries again at HH:MM." (reply part, lane/reply 7e25b7eea, case retry-line-time).
/// Without the verb nothing changes: a refused send reads "failed" with no next try. The arm is taken by one refusal; `fixture reset` clears the
/// arm and the marks with the rest of `outboxHold` (FixtureReset.swift). The test engine never tries the send again by itself.
extension FixtureCore {
    public func fixtureSendRetryAt(_ ms: Int64) { lock.withLock { outboxHold.retryAt = ms } }

    /// At each refusal of a send: the armed time marks this entry and the arm is gone; with no arm the entry is a plain refusal.
    func markRefusedLocked(_ id: String) {
        outboxHold.retrying[id] = outboxHold.retryAt
        outboxHold.retryAt = nil
    }
}
