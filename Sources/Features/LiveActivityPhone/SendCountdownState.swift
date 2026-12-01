#if os(iOS)
import Foundation

/// The content state of a send's activity, built from the outbox entry (screen 69). Pure: the controller passes the moment in.
@MainActor
enum SendCountdownState {
    /// The undo window. `untilMs` is the entry's own end (the outbox crate granted it); the clock reads the fixture clock's `nowMs`, so a
    /// `clock advance` of the test engine moves the activity as it moves the in-app capsule. The total is the window the entry was granted
    /// (UNDO_SEND_DEFAULT_S unless the setting moved it), clamped by UndoCountdown as the composer's own capsule is.
    static func undo(_ entry: OutboxEntry, untilMs: Int64, nowMs: Int64, now: Date) -> SendCountdownAttributes.ContentState? {
        guard untilMs > nowMs else { return nil }
        let window = Int((untilMs - entry.createdAtMs) / 1000)
        let total = UndoCountdown(startedAt: now, seconds: window).total
        let endsAt = now.addingTimeInterval(Double(untilMs - nowMs) / 1000)
        return SendCountdownAttributes.ContentState(
            phase: .undo, startedAt: endsAt.addingTimeInterval(-total), endsAt: endsAt, totalSeconds: Int(total),
            heading: countdownWords.lead, unit: countdownWords.unit, recipient: toLine(recipient(entry)), undoWord: Words.text("Undo"))
    }

    /// The recipient line as drawing 69 sets it, "to Linea Supply": the thread's own sentence "To %@" (a recipient in every language) with its first
    /// letter lowercased at draw time, so the catalogue keeps one sentence. Only the first character of the sentence changes, never the name.
    static func toLine(_ name: String) -> String {
        let line = Words.text("To %@", name)
        guard let first = line.first, !name.hasPrefix(String(first)) || line.count == name.count else { return line }
        return first.lowercased() + line.dropFirst()
    }

    /// The Mac's own sentence "Sending in %@ s" cut at its number: the words before it and after it, in the owner's language, so no word is typed here.
    static var countdownWords: (lead: String, unit: String) {
        let mark = "\u{1}"
        let parts = Words.text("Sending in %@ s", mark).components(separatedBy: mark)
        let lead = (parts.first ?? "").trimmingCharacters(in: .whitespaces)
        let unit = (parts.count > 1 ? parts[1] : "").trimmingCharacters(in: .whitespaces)
        return (lead, unit)
    }

    /// The send is due and waits for the network (the outbox state `waitingForNetwork` or `late`): the outbox line, no countdown.
    static func waiting(_ entry: OutboxEntry, now: Date) -> SendCountdownAttributes.ContentState {
        SendCountdownAttributes.ContentState(
            phase: .waiting, startedAt: now, endsAt: now, totalSeconds: 0,
            heading: Words.text("Outbox · 1 mail"), unit: "", recipient: Words.text("Sends when the network is back"), undoWord: Words.text("Undo"))
    }

    /// The name the owner knows the first recipient by (the inbox row with that address). A reply the fixture queues keeps its recipients in the thread,
    /// not in `draft.to` (FixtureCore.swift:833, "nobody && d.thread == nil"), so with no address the name is the sender of the thread's inbox row.
    private static func recipient(_ entry: OutboxEntry) -> String {
        let rows = AppModel.shared.rows
        if let address = entry.draft.to.first(where: { !$0.trimmingCharacters(in: .whitespaces).isEmpty }) {
            return rows.first { $0.senderAddress == address }?.senderName ?? address
        }
        guard let thread = entry.draft.replyToThreadId else { return "" }
        return rows.first { $0.threadId == thread || $0.messageId == thread }?.senderName ?? ""
    }
}
#endif
