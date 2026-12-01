import Foundation

/// What the keys, the pill, the header and the note do. Each runs on the input frame: the model changes first, the screen follows,
/// and nothing waits for an animation.
extension ThreadPhoneState {
    // MARK: the code pill

    /// The code goes on the clipboard, the message is marked read, the pill says "Copied". The message is never archived.
    @discardableResult
    public func copyCode(_ m: AppModel) -> Bool {
        guard let t = thread(m), let code = t.open.code else { return false }
        ThreadClipboard.put(code)
        copiedFor = t.messageId
        m.perform(.markRead(messageIds: [t.messageId], read: true))
        return true
    }

    // MARK: the foot bar: Done, the field, More

    /// The field (door `iphone-thread.reply`, drawn by the frame as `iphone-thread.key.field`): the reply is a full screen of the root's
    /// stack (the reply part, iphone-reply), not the composer's sheet: it opens on the message it answers.
    @discardableResult
    public func reply(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        m.focus(messageId: id)
        ReplyPhoneState.shared.begin(id, m, at: .tap)   // R2.2: the reply's work before the push (ReplyPhoneOpenLog.swift)
        return PhoneRouter.shared.openPart("iphone-reply", argument: id)
    }

    /// The field's microphone ("Dictate a reply"): the reply on the open message, as `reply`, and its dictation started once it is up (the
    /// reply part's act: the permission card when needed, the listening state when granted).
    @discardableResult
    public func replyByVoice(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        m.focus(messageId: id)
        return ReplyPhoneState.shared.openByVoice(m, messageId: id)
    }

    /// More › Reply all: the Mac quick reply's own reply-all call (ReplyDoors.replyAll, Sources/Features/Shortcuts/Commands.swift:228) fills the
    /// reply box with every recipient, then the reply screen opens on it (it keeps an open box of the same thread, ReplyPhoneState.begin).
    /// That call moves the surface word to the Mac's quick reply; the open mail's word is put back at once, so no Mac word stays on the phone.
    @discardableResult
    public func replyAll(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        sheet = nil
        m.focus(messageId: id)
        let word = m.surface
        guard ReplyDoors.replyAll(m) else { if m.surface != word { m.surface = word }; return false }
        if m.surface != word { m.surface = word }
        return PhoneRouter.shared.openPart("iphone-reply", argument: id)
    }

    /// Done: the mail is done (archived, the inbox's own act and its undo capsule), then back to the list where the capsule shows.
    @discardableResult
    public func done(_ m: AppModel) -> Bool { leave(.archive, m) }

    /// Archive or Snooze through the inbox's own act (same command, same undo capsule), then back to the list. A refusal keeps the mail
    /// open and says why. False when there is no open message.
    @discardableResult
    public func leave(_ action: SwipeAction, _ m: AppModel) -> Bool {
        // R9: never a refusal without a word (probe s57: the guard below returned false and the person saw nothing)
        guard let id = target(m) else { failure = Words.text("%@ was refused", action.title); return false }
        let inbox = InboxPhoneState.shared
        // Ruling R10: Mark done marks the mail done whatever list holds it, by its own id (a snoozed mail opened from the search is in no
        // inbox row): the search's or the window's row for that id, the inbox's same act and capsule
        let listed = inbox.rows(m).first(where: { $0.messageId == id }) ?? (action == .archive ? m.knownRow(id) : nil)
        guard let row = listed else { failure = Words.text("%@ was refused", action.title); return false }
        inbox.act(action, row: row, in: m)
        // refused: the inbox's act wrote its refusal (it writes `failure` exactly when perform's Bool is false; its own Bool says only that it
        // ran). Unit A3.5: never the rows, which hold the act's drawn effect until the store's truth lands
        if inbox.failure != nil {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", action.title)
            return true
        }
        return close(m, showing: id)
    }

    /// The core says this mail is done (archived): the test the Mac's mark-not-done reads (TriageKeys.markNotDone).
    func isDone(_ messageId: String, _ m: AppModel) -> Bool { m.core.state(path: "message/\(messageId)/archived") == "true" }

    /// Ruling R9: Mark not done on a mail that is done brings it back to the inbox by the core's unarchive (the Mac's TriageKeys.markNotDone,
    /// no undo entry); the person stays on the mail and its key reads "Mark done" again. A refusal says why.
    @discardableResult
    public func markNotDone(_ m: AppModel) -> Bool {
        guard let id = target(m), isDone(id, m) else { failure = Words.text("Nothing archived to bring back"); return false }
        guard m.perform(.unarchive(messageIds: [id])) else {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", Words.text("Mark not done"))
            return false
        }
        failure = nil
        return true
    }

    @discardableResult
    public func togglePin(_ m: AppModel) -> Bool {
        guard let id = target(m), let row = m.rows.first(where: { $0.messageId == id }) else { return false }
        return m.perform(.pin(messageId: id, pinned: !row.pinned))
    }

    @discardableResult
    public func markUnread(_ m: AppModel) -> Bool {
        guard let id = target(m) else { return false }
        copiedFor = nil
        ThreadOpenMark.flush()   // unit O2.1: an open's mark read still running lands first, never after this
        ThreadOpenRead.shared.set(nil)   // the sender line draws the row's own word again
        return m.perform(.markRead(messageIds: [id], read: false))
    }

    public func clearFailure() { failure = nil }

    // MARK: reload

    /// Pull to refresh: the held bodies are forgotten, so the next draw reads the stored body (a body that arrived since swaps in place).
    @discardableResult
    public func reload(_ m: AppModel) -> Bool {
        guard let t = thread(m) else { return false }
        ReaderBodies.shared.forget(messageIds: t.earlier.compactMap { $0?.id } + [t.messageId])
        m.refresh()
        return true
    }

    // MARK: the thread's private note (J8.4, screen 32)

    /// The note the core keeps for this thread: first of `notes(target:)`.
    public func note(_ m: AppModel) -> Note? {
        thread(m).flatMap { m.core.notes(target: .thread(threadId: $0.threadId)).first }
    }

    public func openNote(_ m: AppModel) {
        noteDraft = note(m)?.text ?? ""
        sheet = .note
    }

    /// Saves the draft: an edit of the thread's note, or a first note. An empty draft on no note saves nothing.
    @discardableResult
    public func saveNote(_ m: AppModel) -> Bool {
        guard let t = thread(m) else { return false }
        let text = noteDraft.trimmingCharacters(in: .whitespacesAndNewlines)
        let ok: Bool
        if let existing = note(m) {
            ok = m.perform(.editNote(noteId: existing.id, text: text))
        } else if text.isEmpty {
            ok = true
        } else {
            ok = m.perform(.addNote(target: .thread(threadId: t.threadId), text: text))
        }
        if ok { sheet = nil }
        return ok
    }
}
