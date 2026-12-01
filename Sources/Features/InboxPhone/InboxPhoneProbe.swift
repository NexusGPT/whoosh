import Foundation

/// The `rows` answers: the same facts the screen draws, read by the same functions, in the order it draws them.
@MainActor
enum InboxPhoneProbe {
    /// The accounts the top draws as emblems and the rows as tiles, from the engine's list as the last refresh read it (AppModel.accountList: one
    /// engine read per refresh, none here), in its order. `failing`: the accounts whose sync reports an error, from the screen's one syncStates read.
    /// Empty = no account (screen 8c).
    static func marks(_ m: AppModel, failing: Set<String> = []) -> [PhoneAccount] {
        m.accountList.map { a in
            PhoneAccount(id: a.id, name: AccountNames.display(a), address: a.address, colour: a.colour, group: nil, iconId: a.iconId,
                         needsAttention: a.health != nil || failing.contains(a.id))
        }
    }

    /// One account by id from the engine's list, the same on the test engine and the real one (never the test engine's sample file: off it,
    /// PhoneAccounts answers the raw id as the name). An id the engine does not list keeps its id; no drawn row names such an account.
    static func mark(_ id: String, _ m: AppModel, failing: Set<String> = []) -> PhoneAccount {
        marks(m, failing: failing).first { $0.id == id }
            ?? PhoneAccount(id: id, name: id, address: "", colour: "", group: nil, iconId: nil, needsAttention: failing.contains(id))
    }

    /// The peek's third field (screen 11, g1.mjs:10 "Linea Supply · 09:12 · Suppliers"): where the mail is filed, its first label; a mail with no
    /// label is filed in its tab, so the field names the tab, by the strip's own name (PinnedTabs).
    static func peekPlace(_ r: InboxRow, in m: AppModel) -> String { r.labelNames.first ?? PinnedTabs.name(m.tab, m) }

    /// The emblems of the top capsule: the ticked accounts when some are ticked on Mailboxes, else every account (the capsule draws the
    /// first three and "+N").
    static func topMarks(_ accounts: [PhoneAccount], picked: Set<String>) -> [PhoneAccount] {
        picked.isEmpty ? accounts : accounts.filter { picked.contains($0.id) }
    }

    /// The accounts whose sync reports an error, read once (the screen reads it once per drawing; the tiles and the sync line share it).
    static func failing(_ states: [SyncState]) -> Set<String> { Set(states.filter { $0.lastError != nil }.map(\.accountId)) }

    /// "Add account" on screen 8c: the one add-account screen, the quick start part's (lead's note of 19 Nov). False while it is not registered.
    static func addAccount() -> Bool { PhoneRouter.shared.openPart("iphone-add-account") }

    static func list(_ m: AppModel) -> [ControlRow] {
        let s = InboxPhoneState.shared
        let byId = Dictionary(marks(m).map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        return s.rows(m).enumerated().map { i, r in
            let a = byId[r.accountId] ?? mark(r.accountId, m)
            let ax = InboxPhoneActs.rowId(i) + (s.selecting ? ".tick" : "")
            return ["ax": ax, "id": r.messageId, "sender": r.senderName, "subject": r.subject,
                    "preview": r.preview, "unread": r.unread, "pinned": r.pinned, "account": r.accountId,
                    "mark_label": a.markLabel, "mark_colour": a.colour, "mark_icon": a.markIcon, "mark_attention": a.needsAttention,
                    "swipe_leading": s.swipes.leading.rawValue, "swipe_trailing": s.swipes.trailing.rawValue,
                    "selected": s.selected.contains(r.messageId), "labels": r.labelNames, "address": r.senderAddress,
                    "current": InboxPhoneOpenRow.isCurrent(r, frame: PhoneFrameState.shared.context, in: m)]   // the row's lit state (O1, O4)
        }
    }

    static func tabs(_ m: AppModel) -> [ControlRow] {
        // The names the strip draws (PinnedTabs, the Mac's): the probe and the picture read one source.
        InboxPhoneLines.tabStrip(m).enumerated().map { i, t in
            ["ax": "iphone-inbox.tabs.\(i)", "id": t.id, "title": t.name, "unread": t.unread, "on": t.id == m.tab]
        }
    }

    /// `iphone-inbox.accounts`: the accounts the phone draws (id, name, address, colour, group), in its order. No `note` field: the phone draws
    /// no push note, and the cases that read it say so (J7.1 no-push-account-says-so) until the owner gives its words.
    static func inboxAccounts(_ m: AppModel) -> [ControlRow] {
        m.accountList.enumerated().map { i, a in
            ["ax": "iphone-inbox.accounts.\(i)", "id": a.id, "name": AccountNames.display(a), "address": a.address, "colour": a.colour, "group": a.group ?? ""]
        }
    }

    /// `iphone-inbox.state`: the screen's words and modes, each read from what the screen draws (screens 8c, 9, 11 to 15).
    static func state(_ m: AppModel) -> ControlRow {
        let s = InboxPhoneState.shared
        let rows = s.rows(m)
        let net = InboxPhoneNetwork.shared
        var row: ControlRow = ["ax": "iphone-inbox.state", "title": s.title(m), "line": s.line(m), "selecting": s.selecting]
        row["selected_count"] = s.selected.count
        row["inbox_tab_engine_reads"] = InboxTabStrip.engineReads   // unit I2.3: the strip's engine reads since launch (InboxTabStrip)
        row["open_pending"] = InboxPhoneOpenAsk.shared.pending ?? ""; row["open_answer_ms"] = InboxPhoneOpenAsk.shared.answerMs; row["open_hand"] = InboxPhoneOpenAsk.shared.hand   // unit S8.5, S8.12d
        // D5.12: the list's ids changes since launch (one per drawn list), and the last change's ids that left and came (InboxPhoneScreen)
        row["list_id_changes"] = InboxPhoneListIds.changes; row["list_ids_left"] = InboxPhoneListIds.left; row["list_ids_came"] = InboxPhoneListIds.came
        row["selected_words"] = s.selecting ? Words.text("%lld selected", s.selected.count) : ""
        row["filter"] = s.filter?.rawValue ?? ""
        row["filter_menu"] = s.filterMenu ? InboxPhoneActs.filterMenu(in: m).map(\.word) : [String]()
        row["filter_menu_ids"] = s.filterMenu ? InboxPhoneActs.filterMenu(in: m).map(\.id) : [String]()
        row["filter_account"] = s.filterAccount ?? ""
        row["chip"] = s.filter.map { InboxPhoneFilterRead.word(m, $0, account: s.filterAccount) } ?? ""
        row["selection_more"] = s.selectionMore ? InboxPhoneActs.selectionMore(in: m).map(\.word) : [String]()
        row["offline"] = net.offline
        row["banner"] = net.offline ? InboxPhoneBanner.words(InboxPhoneNetwork.lastSync(m.core.syncStates())) : ""
        row["empty"] = emptyKind(m, rows: rows)
        // the words of the empty block drawn (all-done, own-list-empty), from the screen's own function (unit M2.3); none for the other kinds
        let words = InboxPhoneLines.emptyWords(m, title: s.title(m))
        row["empty_words"] = ["all-done", "own-list-empty"].contains(row["empty"] as? String ?? "") ? [words.title, words.line] : [String]()
        row["phone_foot"] = Double(s.phoneFoot)
        row["accounts"] = marks(m).count
        row["header_line"] = InboxPhoneLines.headerLine(m)
        row["top_marks"] = topMarks(marks(m), picked: s.picked).map(\.id)
        row["picked"] = s.picked.sorted()
        row["peek"] = s.peek ?? ""
        row["block_address"] = s.blockAddress(m) ?? ""
        row["label_sheet"] = s.selecting && s.labelSheet ? InboxPhoneActs.labelSheet(in: m).map(\.word) : [String]()
        row["label_sheet_drawn"] = s.labelSheetDrawn   // duo-panes: the copies of the sheet on screen (one asked, one drawn)
        row["rows"] = rows.count
        #if os(iOS)
        row.merge(PhoneStartDiff.fields) { a, _ in a }   // unit ST3: what the first landing changed (PhoneStartDiff)
        #endif
        return row
    }

    /// Which empty state the list draws, in InboxPhoneScreen.content's order: "" when it draws rows.
    static func emptyKind(_ m: AppModel, rows: [InboxRow]) -> String {
        if m.host.kind == .unavailable { return "unavailable" }
        if marks(m).isEmpty { return "no-account" }
        if rows.isEmpty { return InboxPhoneState.shared.filter != nil ? "no-match" : (InboxPhoneLines.ownList(m) ? "own-list-empty" : "all-done") }
        return ""
    }

    /// `iphone-inbox.peek`: the peek's card and its menu while it is up (screen 11), else no row.
    static func peek(_ m: AppModel) -> [ControlRow] {
        let s = InboxPhoneState.shared
        let rows = s.rows(m)
        guard let id = s.peek, let i = rows.firstIndex(where: { $0.messageId == id }) else { return [] }
        let items = InboxPhoneActs.rowMenu(rows[i], index: i, in: m)
        return [["ax": "iphone-inbox.peek", "id": id, "row": i, "subject": rows[i].subject, "sender": rows[i].senderName,
                 "place": peekPlace(rows[i], in: m), "labels": rows[i].labelNames, "tab": PinnedTabs.name(m.tab, m),
                 "items": items.map(\.id), "words": items.map(\.word)]]
    }
}
