import Foundation
import Observation

/// The engine's own index figures for Settings > Search (unit X1, the lead's ruling X1.1, 28 Nov; the owner, 28 Nov 17:25): N = the mails whose chunks are all in the meaning index, M = the mails stored, summed over EVERY
/// folder `reply/progress` returns (messages, bodies, indexed per folder), the same state path on the real core (engine replies.rs) and the test
/// engine (FixtureReplies.swift), so the card has ONE source. X1.7: the meaning index embeds every stored body whatever its folder's replies
/// switch (store realcore.rs `bodies_to_index_after`, read by indexer.rs `backfill`), so no folder is left out and reply/sources is not read.
struct SAIIndexFigures: Equatable, Sendable {
    var indexed: UInt64 = 0
    var messages: UInt64 = 0
    var bodies: UInt64 = 0

    /// The JSON answer summed over every folder it lists.
    static func of(progress: String?) -> SAIIndexFigures {
        func u64(_ v: Any?) -> UInt64 { (v as? NSNumber)?.uint64Value ?? 0 }
        let rows = progress.flatMap { $0.data(using: .utf8) }.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [[String: Any]] ?? []
        var sum = SAIIndexFigures()
        for p in rows { sum.indexed += u64(p["indexed"]); sum.messages += u64(p["messages"]); sum.bodies += u64(p["bodies"]) }
        return sum
    }
}

/// X1.2: read off the main thread, once when the page opens, then at each progress the core announces while the page is shown, at most one read
/// per EMBED_NOTIFY_MS (the engine's own pace). IX1a: the phone's index watch reads too (`watch`), at each move of the app and once a minute while
/// the index works, page closed. The page's leaf reads `figures`, the one observed value. IX1a: the log line is the watch's (PhoneIndexWatch).
@MainActor @Observable
final class SAIIndexCount {
    static let shared = SAIIndexCount()
    /// X1.8: nil until the first read of this launch has landed (the card then says nothing it has not read); kept when the page closes, so a
    /// page opened again shows the last figures at once and the new read replaces them.
    private(set) var figures: SAIIndexFigures?
    @ObservationIgnored private var subscription: UInt64?
    @ObservationIgnored private var queued = false
    @ObservationIgnored private let sink = SAIIndexSink()

    func open() {
        guard subscription == nil else { return }
        subscription = AppModel.shared.core.subscribe(stream: .syncStatus, sink: sink)
        read(wait: false)
    }

    func close() {
        if let id = subscription { AppModel.shared.core.unsubscribe(subscription: id) }
        subscription = nil
    }

    /// One read for a burst of announcements: the first queues it, the rest join it. `watch`: the index watch's read, with the page closed too.
    func read(wait: Bool = true, watch: Bool = false) {
        guard subscription != nil || watch, !queued else { return }
        queued = true
        let core = AppModel.shared.core
        Task.detached(priority: .utility) {
            if wait { try? await Task.sleep(for: .milliseconds(WhooshConstants.EMBED_NOTIFY_MS)) }
            let f = SAIIndexFigures.of(progress: core.state(path: "reply/progress"))
            await MainActor.run { SAIIndexCount.shared.land(f, watch: watch) }
        }
    }

    private func land(_ f: SAIIndexFigures, watch: Bool) {
        queued = false
        guard subscription != nil || watch else { return }
        if f != figures { figures = f }
        #if os(iOS)
        PhoneIndexWatch.shared.landed(f)   // IX1a: the state word, the card's note and the log line
        #endif
    }
}

/// Receives the core's events on any thread; only a folder's progress asks a read, and only the kind crosses to the main actor.
final class SAIIndexSink: EventSink, @unchecked Sendable {
    func onEvent(event: CoreEvent) {
        guard case .replySourceProgress = event else { return }
        Task { @MainActor in SAIIndexCount.shared.read() }
    }
}
