import Foundation

/// What a row swipe does. Four swipes (short and long, to the right and to the left) each run one of these; the owner sets the four
/// (SwipeSettings). The defaults are the accepted drawing's (screen 64): right short Done, right long Mark unread (the accepted drawing, screen 64; Pin is one pick away),
/// left short Snooze, left long Label. Every word comes from the catalogue; `archive` is the act the Mac names Done.
public enum SwipeAction: String, CaseIterable, Sendable {
    case archive, snooze, pin, read, label

    /// The act's NAME wherever it is offered as a choice (the long-press menu, the selection bar, Settings' slot values, a refusal's sentence).
    /// The archive act is "Mark done", the Mac's own word (MacFootHints.swift:22; drawings 11 and 12). The word under a swiped row is `word(unread:)`.
    public var title: String {
        switch self {
        case .archive: Words.text("Mark done")
        case .snooze: Words.text("Snooze")
        case .pin: Words.text("Pin")
        case .read: Words.text("Mark unread")
        case .label: Words.text("Label")
        }
    }

    /// The word under a swiped row and the name of the row's accessibility action: "Done", as the drawings 3 and 64 draw it under the row.
    /// Read follows the row's own state (an unread row offers "Mark read", a read row "Mark unread").
    public func word(unread: Bool?) -> String {
        switch self {
        case .archive: Words.text("Done")
        case .snooze: Words.text("Snooze")
        case .pin: Words.text("Pin")
        case .read: unread == true ? Words.text("Mark read") : Words.text("Mark unread")
        case .label: Words.text("Label")
        }
    }

    /// The capsule's verb after the act.
    public var done: String {
        switch self {
        case .archive: Words.text("Marked done")
        case .snooze: Words.text("Snoozed")
        case .pin: Words.text("Pinned")
        case .read: Words.text("Marked read")
        case .label: Words.text("Label")
        }
    }

    public var symbol: String {
        switch self { case .archive: "checkmark"; case .snooze: "clock"; case .pin: "pin"; case .read: "envelope.open"; case .label: "tag" }
    }

    /// Done and Snooze take the row out of the list (Snooze once its time is picked); Pin and Read change it in place; Label opens its picker.
    public var removesRow: Bool { self == .archive || self == .snooze }

    /// True when the row leaves on the release frame (Done). Snooze asks for a time first, so its row settles back until the time is picked.
    public var leavesAtOnce: Bool { self == .archive }

    /// The core's command for this act on one row. Snooze carries the time the sheet picked (SnoozeRequest), else tomorrow morning.
    /// Label has no command of its own: its picker names the label. The value below is never sent (SwipeCommit opens the picker instead).
    @MainActor
    func command(_ row: InboxRow) -> Command {
        switch self {
        case .archive: .archive(messageIds: [row.messageId])
        case .snooze: .snooze(messageIds: [row.messageId], when: SnoozeRequest.shared.consume() ?? .tomorrowMorning)
        case .pin: .pin(messageId: row.messageId, pinned: !row.pinned)
        case .read: .markRead(messageIds: [row.messageId], read: row.unread)
        case .label: .label(messageIds: [row.messageId], labelName: "", createIfMissing: false)
        }
    }
}
