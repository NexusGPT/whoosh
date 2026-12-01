import Foundation

/// Where a reply's begin ran: in the open mail's tap (ThreadPhoneState.reply, before the push) or at the page's appearance (every other door).
enum ReplyPhoneOpenAt: String { case tap, appear }

/// UNIT R2 (the lead's order of 29 Nov 2026 01:14; the owner's phone, build fc9ff6459: one tap on Reply held the main thread 764 ms; the owner:
/// "it needs to be sub 100ms").
/// - R2.1: ONE line per reply open, `ui: reply open at=tap|appear make_ms=N core_ms=N total_ms=N`: ReaderThread.make in begin, the whole of
///   q.openReply, and begin from its first line to its last. Numbers and code words only, nothing of a mail. Written through the act log's door
///   for a part's own line (PhoneActLog.searchRest), on iOS.
/// - R2.2: the open mail's Reply begins the reply IN THE TAP, so its writes land before the update; the page's appearance then finds that open
///   (the same message, the open mark the tap left, the reply open) and writes nothing. The test is taken once: a later appearance begins as before.
@MainActor
enum ReplyPhoneOpenLog {
    /// The open the tap began: its message and the open mark it left.
    private static var tapped: (id: String, mark: Int)?
    /// The appearance found the tap's open: read once by the page's onAppear, which starts the focus asks the open mark's onChange never sees.
    private static var skipped = false

    /// R2.2: true when the page's appearance finds the open the tap began for `id`, untouched since: begin then writes nothing.
    static func begunInTap(_ id: String, at: ReplyPhoneOpenAt, _ s: ReplyPhoneState) -> Bool {
        guard at == .appear, let t = tapped else { return false }
        tapped = nil
        guard t.id == id, t.mark == s.openMark, s.messageId == id, s.thread != nil, s.q.isOpen else { return false }
        skipped = true
        return true
    }

    /// The page's onAppear: whether this appearance found the tap's open (read once).
    static func takeSkipped() -> Bool {
        defer { skipped = false }
        return skipped
    }

    /// R2.1: begin's work, timed; the tap's open kept for the appearance (R2.2); then the one line.
    static func timed(_ at: ReplyPhoneOpenAt, _ id: String, from t0: CFAbsoluteTime, _ s: ReplyPhoneState, _ work: (inout Clock) -> Void) {
        var c = Clock()
        work(&c)
        let total = ms(since: t0)
        if at == .tap { tapped = (id, s.openMark) }
        #if os(iOS)
        PhoneActLog.searchRest("ui: reply open at=\(at.rawValue) make_ms=\(c.makeMs) core_ms=\(c.coreMs) total_ms=\(total)")
        #endif
    }

    /// The two parts of begin the line names, each timed where it runs.
    @MainActor struct Clock {
        var makeMs = 0
        var coreMs = 0
        mutating func make<T>(_ f: () -> T) -> T { let t0 = CFAbsoluteTimeGetCurrent(); let v = f(); makeMs = ReplyPhoneOpenLog.ms(since: t0); return v }
        mutating func core<T>(_ f: () -> T) -> T { let t0 = CFAbsoluteTimeGetCurrent(); let v = f(); coreMs = ReplyPhoneOpenLog.ms(since: t0); return v }
    }

    nonisolated static func ms(since t0: CFAbsoluteTime) -> Int { Int(((CFAbsoluteTimeGetCurrent() - t0) * 1000).rounded()) }
}
