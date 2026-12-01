#if os(iOS)
import Foundation

/// UNIT ST3 (the lead's order of 29 Nov 09:07; the owner's phone: 5 runs per inbox line at a start): what the first landing changed against the
/// start's drawing, once, served on `rows iphone-inbox.state` and as ONE `ui: start diff` line: marks changed, rows new, gone, moved, each differing
/// field by its NAME (never a value), ms to a second landing within `window` (else -1), the diff's own cost. It repairs nothing. Plain statics.
@MainActor
enum PhoneStartDiff {
    static let window = 5_000   // ms, the lead's order: a second landing counts within 5 s of the first
    private static var landings = 0, firstAt: UInt64 = 0, secondMs = -1, waited = false
    private static var found: PhoneStartFound?
    private(set) static var logged = false
    private static let queue = DispatchQueue(label: "whoosh.phone-start-diff", qos: .utility)
    private static var now: UInt64 { DispatchTime.now().uptimeNanoseconds }

    /// landRows' first line, before its assignment: the first landing hands back the act landRows runs after takeRows; the second gives its time.
    static func landed(_ m: AppModel) -> [() -> Void] {
        landings &+= 1
        if landings == 2 { let ms = Int((now - firstAt) / 1_000_000); if ms <= window { secondMs = ms }; write() }
        guard landings == 1 else { return [] }
        let t0 = now; firstAt = t0
        let kept = m.rows, before = InboxPhoneProbe.marks(m, failing: InboxPhoneProbe.failing(PhoneListFacts.shared.syncStates)), ns0 = now - t0
        DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(window)) { MainActor.assumeIsolated { waited = true; write() } }
        return [{
            let t1 = now
            let marks = changed(before, InboxPhoneProbe.marks(m, failing: InboxPhoneProbe.failing(PhoneListFacts.shared.syncStates)))
            let landed = m.rows, mainNs = ns0 + now - t1
            queue.async {
                let t2 = DispatchTime.now().uptimeNanoseconds
                var f = PhoneStartDiff.diff(kept, landed)
                f.marks = marks; f.us = Int((mainNs + DispatchTime.now().uptimeNanoseconds - t2) / 1_000)
                let g = f
                DispatchQueue.main.async { MainActor.assumeIsolated { found = g; write() } }
            }
        }]
    }

    /// The line, once: the diff done, and the second landing come or the window ended.
    private static func write() {
        guard !logged, let f = found, secondMs >= 0 || waited else { return }
        logged = true
        PhoneActLog.searchRest("ui: start diff marks=\(f.marks) new=\(f.new) gone=\(f.gone) moved=\(f.moved) fields=\(f.word) second_ms=\(secondMs) us=\(f.us)")
    }

    /// InboxPhoneProbe.state's fields: -1 until the diff is done.
    static var fields: [String: Any] {
        ["start_mark_changes": found?.marks ?? -1, "start_row_diff": found?.fields ?? [String: Int](), "start_rows_new": found?.new ?? -1,
         "start_rows_gone": found?.gone ?? -1, "start_rows_moved": found?.moved ?? -1, "start_second_landing_ms": secondMs,
         "start_diff_us": found?.us ?? -1, "start_diff_logged": logged]
    }

    /// The accounts whose mark differs (one missing on a side differs).
    nonisolated static func changed(_ a: [PhoneAccount], _ b: [PhoneAccount]) -> Int {
        let old = Dictionary(a.map { ($0.id, $0) }, uniquingKeysWith: { x, _ in x }), new = Dictionary(b.map { ($0.id, $0) }, uniquingKeysWith: { x, _ in x })
        return Set(old.keys).union(new.keys).filter { old[$0] != new[$0] }.count
    }

    /// The kept rows against the landed ones, by messageId.
    nonisolated static func diff(_ kept: [InboxRow], _ landed: [InboxRow]) -> PhoneStartFound {
        var at: [String: Int] = [:], seen = Set<String>(), f = PhoneStartFound()
        for (i, r) in kept.enumerated() where at[r.messageId] == nil { at[r.messageId] = i }
        for (j, b) in landed.enumerated() {
            guard let i = at[b.messageId] else { f.new &+= 1; continue }
            seen.insert(b.messageId)
            if i != j { f.moved &+= 1 }
            for name in changed(kept[i], b) { f.fields[name, default: 0] &+= 1 }
        }
        f.gone = at.count - seen.count
        return f
    }

    /// The names of the fields that differ between two rows of one id (InboxRow's 14 other fields, in their order).
    nonisolated static func changed(_ a: InboxRow, _ b: InboxRow) -> [String] {
        if a == b { return [] }
        let same: [(String, Bool)] = [("threadId", a.threadId == b.threadId), ("accountId", a.accountId == b.accountId), ("senderName", a.senderName == b.senderName),
            ("subject", a.subject == b.subject), ("preview", a.preview == b.preview), ("receivedAtMs", a.receivedAtMs == b.receivedAtMs), ("unread", a.unread == b.unread),
            ("pinned", a.pinned == b.pinned), ("labelNames", a.labelNames == b.labelNames), ("attachmentCount", a.attachmentCount == b.attachmentCount),
            ("threadCount", a.threadCount == b.threadCount), ("senderAddress", a.senderAddress == b.senderAddress), ("decidedBy", a.decidedBy == b.decidedBy),
            ("reminderFired", a.reminderFired == b.reminderFired)]
        return same.filter { !$0.1 }.map(\.0)
    }
}

/// What the start's diff found: counts and field names only.
struct PhoneStartFound: Sendable {
    var marks = 0, new = 0, gone = 0, moved = 0, us = 0, fields: [String: Int] = [:]
    var word: String { fields.isEmpty ? "none" : fields.sorted { $0.key < $1.key }.map { "\($0.key):\($0.value)" }.joined(separator: ",") }
}
#endif
