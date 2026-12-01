import Foundation

/// What the inbox is titled while accounts are ticked or a mailbox, label or smart folder is open (the inbox part calls this: docs/lanes/mailboxes.md,
/// the patch in _captures/mailboxes/outside-owns.patch).
@MainActor
enum MailboxesScope {
    /// "3 of 30 shown": the ticked accounts over all of them.
    static func shown(_ n: Int, of total: Int) -> String { Words.text("%lld of %lld shown", n, total) }

    /// The name of what the list shows when no account is ticked: a smart folder, a label or a mailbox. nil = All Inboxes.
    static func scopeName(_ m: AppModel) -> String? {
        if let id = m.smartFolderId { return SidebarData.smartFolders(core: m.core).first { $0.id == id }?.name }
        if let id = m.labelId { return LabelFilter.name(id) }
        guard let box = m.mailbox else { return nil }
        let names = ["Outbox"] + SidebarState.mailboxes.map(\.name) + SidebarState.views.map(\.name)
        return names.first { SidebarState.mailbox(for: "mailbox." + SidebarState.slug($0)) == box }.map { Words.text($0) }
    }
}
