import Foundation

/// Root, 20 Nov (lead's decision): a mail of the design file's open thread that is not a list row (thr-01-m1, thr-01-m2) serves the file's own
/// `first_line` as its preview ON THE PHONE, so the open mail's folded mails show their first words as the drawing (frame 23) does. On the Mac
/// it stays "" while the Mac is frozen: its reader shows "Not downloaded yet" for them (noted for the Mac's next open round). One source for
/// `message(messageId:)` and the state path `message/<id>/preview`. Nothing to reset: the value is the file's.
extension FixtureCore {
    func openThreadPreviewLocked(_ tm: FixtureFile.ThreadMessage) -> String {
        #if os(iOS)
        return tm.first_line ?? ""
        #else
        return ""
        #endif
    }

    /// `message/<id>/preview`: the preview `message(messageId:)` serves; nil for an id the engine does not hold.
    func servedPreviewLocked(_ id: String) -> String? {
        if let m = fxMessage(id) { return m.preview }
        if let entry = sampleThreadEntryLocked(id) { return openThreadPreviewLocked(entry.1) }
        guard let tm = fx.open_thread?.messages?.first(where: { $0.id == id }) else { return nil }
        return openThreadPreviewLocked(tm)
    }

    /// Root, 20 Nov (grant 30; the lead's reading of the film a5: the second sample mail showed "Message 1 … Not downloaded yet"): an earlier
    /// mail of a sample thread (the design file's `sample_threads`): its list row and itself, or nil.
    func sampleThreadEntryLocked(_ id: String) -> (FixtureFile.Message, FixtureFile.ThreadMessage)? {
        for (rowId, thread) in fx.sample_threads ?? [:] {
            if let tm = thread.messages.first(where: { $0.id == id }), let row = fxMessage(rowId) { return (row, tm) }
        }
        return nil
    }

    /// The earlier mail as the engine serves a message: its author's name and address (the row's sender, else the owner of the row's
    /// account), the thread's subject, its day as its time, its first words as its preview (on the phone; the Mac stays frozen, as for
    /// the open thread's folded mails).
    func sampleThreadMessageLocked(_ id: String) -> Message? {
        guard let entry = sampleThreadEntryLocked(id) else { return nil }
        let (row, tm) = entry
        let owner = fx.accounts.first { $0.id == row.account }?.address ?? ""
        let from = tm.from == row.sender ? row.from : owner
        return Message(id: id, threadId: threadIdOf(row), accountId: row.account, senderName: tm.from, fromAddress: from,
                       to: [tm.from == row.sender ? owner : row.from], subject: row.subject, preview: openThreadPreviewLocked(tm),
                       receivedAtMs: Self.threadTimeMs(tm.time ?? "", now: clock.nowMs()) ?? 0, read: true, archived: false, folder: "Inbox",
                       attachmentNames: tm.attachments ?? [], loginCode: nil, trackersBlocked: 0, replyToName: nil)
    }
}
