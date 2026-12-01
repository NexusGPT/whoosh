import Foundation
import Observation

/// What the Mailboxes screen holds itself: which of its two screens is up (16 the mailboxes, 17 the accounts at once) and whether Edit is on.
/// Screen 17 is the same surface in place (`iphone-mailboxes`): the phone has one NavigationStack and Mailboxes is its root, so no page can be
/// pushed on it (docs/IPHONE-CONTRACT.md section 0). The ticked accounts stay `InboxPhoneState.picked`, the one value the inbox reads.
@MainActor @Observable
final class MailboxesPhoneState {
    static let shared = MailboxesPhoneState()

    enum Mode: String { case mailboxes, accounts }

    var mode = Mode.mailboxes
    var editing = false
    @ObservationIgnored private var resetToken: NSObjectProtocol?

    private init() {
        // `fixture reset` puts the view state back (PhoneRouter does the same for the stack): screen 16, Edit off, nothing ticked, nothing hidden.
        // queue nil: the block runs on the posting thread at once, which is the main actor (FixtureEvents posts there), as PhoneRouter's does.
        resetToken = NotificationCenter.default.addObserver(forName: FixtureEvents.name("reset"), object: nil, queue: nil) { _ in
            MainActor.assumeIsolated { MailboxesPhoneState.shared.fixtureReset() }
        }
    }

    private var model: AppModel { .shared }
    private var inbox: InboxPhoneState { .shared }

    /// The ticked accounts; empty = every account.
    var picked: Set<String> { inbox.picked }
    var hidden: Set<String> { SidebarState.shared.hidden }

    /// Back on screen 16 with Edit off (Done, Back, and every way into the inbox).
    func leave() { mode = .mailboxes; editing = false }

    private func fixtureReset() {
        leave()
        if !inbox.picked.isEmpty { inbox.picked = [] }
        if !SidebarState.shared.hidden.isEmpty { SidebarState.shared.hidden = [] }
    }

    /// Opens `selection` in the inbox over the accounts ticked now: the Mac sidebar's own door (`SidebarState.showInList`) writes the mailbox, the label
    /// or the smart folder, the account scope goes first so the list is read once for the pair.
    func open(_ selection: String) {
        inbox.apply(model)
        SidebarState.shared.showInList(selection, model: model)
        leave()
        PhoneRouter.shared.showInbox()
        model.surface = "iphone-inbox"
    }

    /// A tap on a row of screen 16. In Edit a mailbox that may be hidden is shown or hidden; every other row opens.
    @discardableResult
    func tap(_ row: MailboxesRow) -> Bool {
        if editing, row.kind == .mailbox, MailboxesModel.hideable(row.key) {
            if SidebarState.shared.hidden.contains(row.key) { SidebarState.shared.hidden.remove(row.key) } else { SidebarState.shared.hidden.insert(row.key) }
            return true
        }
        open(row.selection)
        return true
    }

    /// A chip: All clears the ticks, an account chip picks that account alone (again clears), "+N" opens screen 17.
    func chip(_ id: String) {
        switch id {
        case "all": inbox.picked = []
        case "more": mode = .accounts; return
        default: inbox.picked = inbox.picked == [id] ? [] : [id]
        }
        inbox.apply(model)
    }

    func toggleEditing() { editing.toggle() }

    // MARK: screen 17

    func toggleAccount(_ id: String) {
        if inbox.picked.contains(id) { inbox.picked.remove(id) } else { inbox.picked.insert(id) }
    }

    func allAccounts() { inbox.picked = [] }

    /// "Show selected": the inbox over the ticked accounts. False with nothing ticked (the button is not drawn then).
    @discardableResult
    func showSelected() -> Bool {
        guard !inbox.picked.isEmpty else { return false }
        open("mailbox.all-inboxes")
        return true
    }
}
