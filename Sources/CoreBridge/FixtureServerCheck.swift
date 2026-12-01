import Foundation

/// Unit P2 (the lead's ruling P2.4): the test engine's twin of the engine's `check_server_now` (the phone's pull). Nothing leaves this Mac:
/// no server is asked. One check waits a short made-up wait (the stand-in for a server's answer, well under REFRESH_WAIT_S), then adds ONE
/// made-up mail to the first account asked (an empty list: the first account listed), so a driven check sees "a pull, the mark, a new line".
/// As on the engine, calls made while a check runs join it: two calls at the same time make one check. Counted since launch (a check reads
/// the count before and after a step, as `FixtureProviderRequests`).
public enum FixtureServerCheck {
    /// The made-up wait of one check, in milliseconds.
    static let madeUpWaitMs: UInt64 = 600
    /// Ruling P2.8: the call is a plain blocking one, as the engine's. One lock guards the count and the check running now; a caller that
    /// joins waits on it until that check ended.
    private static let gate = NSCondition()
    nonisolated(unsafe) private static var ran = 0
    nonisolated(unsafe) private static var running: Int?
    nonisolated(unsafe) private static var ended = 0
    /// How many checks the test engine ran since launch.
    public static var count: Int { gate.lock(); defer { gate.unlock() }; return ran }

    /// Joins the check running now (waits until it ended), or runs a new one made of `body` on the caller's thread (counted once).
    /// Blocks the caller: never call it on the main thread.
    static func join(_ body: (Int) -> Void) {
        gate.lock()
        if let n = running {
            while ended < n { gate.wait() }
            gate.unlock()
            return
        }
        ran += 1
        let n = ran
        running = n
        gate.unlock()
        body(n)
        gate.lock()
        running = nil
        ended = n
        gate.broadcast()
        gate.unlock()
    }
}

extension FixtureCore {
    /// The twin's plain form (ruling P2.8): the made-up wait is a sleep on the caller's thread, a background one (the phone's pull calls it
    /// on a detached task).
    public func checkServerNow(accountIds: [String]) -> [ServerCheckAnswer] {
        let ids = accountIds.isEmpty ? accounts().map(\.id) : accountIds
        let first = ids.first
        FixtureServerCheck.join { n in
            Thread.sleep(forTimeInterval: Double(FixtureServerCheck.madeUpWaitMs) / 1000)
            guard let first else { return }
            // a made-up mail on a reserved domain (RFC 2606), filed as every arrival is; the store's change feed brings it to the list
            _ = try? deliverArrival(id: "pulled-\(n)", account: first, from: "news@made-up.example", sender: "Made-up Sender",
                                    subject: "Pulled from the server \(n)", body: "A made-up mail the test engine's server check found.")
        }
        return ids.map { ServerCheckAnswer(accountId: $0, outcome: .checked) }
    }
}
