import Foundation
import Observation

/// The iPhone inbox's one state object: the undo capsule, the refusal line, the swipe picks, the Mailboxes selection, the multi-select,
/// the filter and the long-press peek. Mail data stays in the core and AppModel; this holds only what the screen owns.
/// Selection acts live in InboxPhoneSelection.swift; `undo` and `failure` are written there too, so they are `internal(set)`, never `private(set)`.
@MainActor @Observable
public final class InboxPhoneState {
    public static let shared = InboxPhoneState()

    /// The undo capsule: what the last act did, until its window closes (UNDO_SEND_DEFAULT_S) or Undo is used.
    /// `junk`: the mail Junk moved, which Undo moves back with the engine's `markNotSpam` (markSpam writes no undo entry).
    public struct UndoNote: Equatable { public let verb: String; public let sender: String; public let at: Date; public var junk: [String] = [] }
    public internal(set) var undo: UndoNote?
    /// A refused act in words, naming the account; the row stays where it was.
    public internal(set) var failure: String?
    public var swipes = SwipeSettings.load() { didSet { swipes.save() } }
    /// The Mailboxes ticks: empty = All Inboxes.
    public var picked: Set<String> = []
    public var selecting = false
    public var selected: Set<String> = []
    /// The selection bar's More menu is open.
    public var selectionMore = false
    public private(set) var refreshedAt = Date()
    public var searching = false
    /// The filter on (screen 13), nil = every row; `filterMenu`: its menu is open.
    public var filter: InboxPhoneFilter?
    /// This account only: the account it was picked for (frozen at the pick, so the list never changes account under the person).
    public var filterAccount: String?
    public var filterMenu = false
    /// The message whose peek and menu are up (screen 11), nil = none.
    public var peek: String?
    /// The message whose Block sender confirm is up, nil = none. Nothing is blocked before its Block.
    public var blockAsk: String?
    /// The selection's label sheet is up (screen 12); `labelSheetDrawn`: its copies on screen (duo-panes: each drawn copy adds one, then takes it back).
    public var labelSheet = false
    @ObservationIgnored public var labelSheetDrawn = 0
    /// The phone's bottom edge (global) the screen lays its empty block against (screen bottom + safe area), for the socket's check.
    @ObservationIgnored public var phoneFoot: CGFloat = 0

    private init() {}

    public var undoWindow: UndoCountdown? { undo.map { UndoCountdown(startedAt: $0.at) } }

    public func undoVisible(now: Date = Date()) -> Bool {
        guard let w = undoWindow else { return false }
        return !w.isExpired(at: now)
    }

    /// The rows the list shows: the core's rows for the tab, narrowed to the ticked accounts (a pinned mail stays, as on every account
    /// filter of the Mac: J1.4/on-every-account-filter), then to the filter.
    public func rows(_ m: AppModel) -> [InboxRow] {
        guard !m.accountList.isEmpty else { return [] }   // no account (screen 8c): no row is shown; the list is read once per refresh (AppModel)
        let scoped = picked.count > 1 ? m.rows.filter { $0.pinned || picked.contains($0.accountId) } : m.rows
        guard let filter else { return scoped }
        return InboxPhoneFilterRead.shared.rows(m, filter, account: filterAccount, picked: picked, scoped: scoped)
    }

    public func title(_ m: AppModel) -> String {
        switch picked.count {
        case 0: MailboxesScope.scopeName(m) ?? Words.text("All inboxes")   // the Mac's name (SidebarState); a mailbox, a label or a smart folder when one is open
        case 1: InboxPhoneProbe.mark(picked.first!, m).name
        default: Self.severalTitle   // several accounts ticked: a noun; the count is the line under it (line(_:))
        }
    }

    /// One act on the row at `index` of the list as shown. Feedback on the same frame: the model changes at once.
    /// Returns false only when there is no such row. A refusal keeps the row and names the account.
    @discardableResult
    public func act(_ action: SwipeAction, row index: Int, in m: AppModel) -> Bool {
        let visible = rows(m)
        guard visible.indices.contains(index) else { return false }
        return act(action, row: visible[index], in: m)
    }

    /// The same act when the caller already holds the row (the swipe row reads the list once, not twice).
    @discardableResult
    public func act(_ action: SwipeAction, row: InboxRow, in m: AppModel) -> Bool {
        if m.perform(action.command(row)) {
            failure = nil
            if action.removesRow { undo = UndoNote(verb: action.done, sender: row.senderName, at: Date()) }
        } else {
            failure = m.lastFailure.map { "\($0.accountName): \($0.reasonWords)" } ?? Words.text("%@ was refused", action.title)
        }
        return true
    }

    @discardableResult
    public func undoLast(_ m: AppModel) -> Bool {
        let back: Command = undo.map { $0.junk.isEmpty ? .undo : .markNotSpam(messageIds: $0.junk) } ?? .undo
        guard m.perform(back) else { failure = m.lastFailure?.reasonWords; return false }
        undo = nil
        return true
    }

    public func expireUndo() { undo = nil }
    public func clearFailure() { failure = nil }

    /// Read the core again; the rows on screen stay until the new read lands.
    public func refresh(_ m: AppModel) {
        m.refresh()
        refreshedAt = Date()
    }

    /// Unit P2: a pull is running (its server check, then the store's read). The system's refresh mark is up exactly while `pull` is awaited.
    public private(set) var pulling = false
    @ObservationIgnored private var pullTask: Task<Void, Never>?

    /// Pull down on the list (the lead's ruling P2.3): asks the engine to check the server now for the list's accounts (the ticked ones, else
    /// every account) and awaits it, then reads the store again as `refresh` does. The engine answers within REFRESH_WAIT_S; its call blocks
    /// the thread that makes it (ruling P2.8), so it runs on a detached task and the main thread is never held. New mail also reaches the
    /// list by the store's change feed. The pull says no sentence: with no network the list's offline line says so. A second pull while one
    /// runs joins it.
    public func pull(_ m: AppModel) async {
        #if os(iOS)
        BackgroundWork.noteOwnerActivity()   // ST5 PD2a: the pull's start is the owner acting: the index rests through the pull
        #endif
        if let running = pullTask { await running.value; return }
        let core = m.core
        let ids = picked.sorted()
        let task = Task.detached { _ = core.checkServerNow(accountIds: ids) }
        pullTask = task
        pulling = true
        await task.value
        pullTask = nil
        pulling = false
        refresh(m)
        #if os(iOS)
        BackgroundWork.noteOwnerActivity()   // ST5 PD2a: the check's answer landed (new mail in the store, the list's read asked): the quiet time runs from here
        #endif
    }

    /// The pull as a control starts it (no finger): the same path, not awaited by the caller.
    public func startPull(_ m: AppModel) { Task { await pull(m) } }
}
