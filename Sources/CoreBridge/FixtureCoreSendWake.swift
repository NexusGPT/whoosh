import Foundation

/// Root round 16k: the test engine announces a send's end by itself, as the real engine does (its timer thread ticks the outbox every OUTBOX_TICK_MS,
/// core/crates/engine/src/outbox_tick.rs, and forwards each OutboxTick on StreamKind::Outbox). Before this, `settleOutboxLocked` queued the tick and
/// `sendCompleted` in `pending`, and only the next command or `clock advance` emitted them: a reply's card stayed on "sending" long after its 10 s window
/// (lead's rounds 14b and 18, the open mail check). One wake-up per undoable or scheduled entry, at its due time on the TEST clock (FixtureClock.nowMs),
/// settles and emits. A settle happens once: an Undo or a `clock advance` that came first leaves the wake-up nothing to emit.
/// PHONE ONLY (lead's limit): the Mac's test copies run this file and the Mac is frozen, so no Mac event may arrive at another moment.
#if os(iOS)
extension FixtureCore {
    /// Called with the lock held, right after an entry that waits for `dueMs` is appended (queueSendLocked, scheduleLocked).
    func wakeAtDueLocked(_ dueMs: Int64) {
        let wait = max(0, Double(dueMs - clock.nowMs()) / 1000)
        DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [weak self] in self?.settleDue(dueMs) }
    }

    /// Settles what is due now and emits it. If the test clock has not reached `dueMs` yet (it was set back), it waits again for the rest.
    func settleDue(_ dueMs: Int64) {
        let (settled, early): (Bool, Bool) = lock.withLock {
            if clock.nowMs() < dueMs { return (false, true) }
            settleOutboxLocked()
            return (!pending.isEmpty, false)
        }
        if early { lock.withLock { wakeAtDueLocked(dueMs) }; return }
        if settled { emit() }
    }
}
#endif
