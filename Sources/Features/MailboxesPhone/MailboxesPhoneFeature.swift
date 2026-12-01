import Foundation

/// The Mailboxes screen on the socket. ax ids follow `<surface>.<region>[.<element>...]` (docs/IPHONE-CONTRACT.md section 2). Every drawn control has the
/// act of the same id, and every act below has a drawn control, but the legacy doors other parts' checks walk (`.settings`, and `.all`, `.labels`,
/// `.show-selected`, `.account.<id>.tick`, which are drawn with those very ids) are kept as they were.
/// The rows are made from `MailboxesModel`, the value the view draws from, so what the socket says is what is on the screen.
/// Listed in FeatureRegistry.all before InboxPhoneFeature (the lead's patch): the first feature that answers an id wins, and the inbox part's old
/// `iphone-mailboxes.*` entries are then shadowed until that part drops them.
public enum MailboxesPhoneFeature: FeatureModule {
    public static let id = "mailboxesphone"
    public static let surfaces: [String] = ["iphone-mailboxes"]

    private static var st: MailboxesPhoneState { .shared }
    private static let ax = "iphone-mailboxes"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "\(ax).title": { m in [MailboxesPhoneProbe.title(m)] },
            "\(ax).state": { m in [MailboxesPhoneProbe.state(m)] },
            "\(ax).chips": { m in MailboxesPhoneProbe.chips(m) },
            "\(ax).rows": { m in MailboxesPhoneProbe.rows(m) },
            "\(ax).accounts": { m in MailboxesPhoneProbe.accounts(m) },
            "\(ax).add-door": { _ in [MailboxesPhoneProbe.addDoor()] },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        let m = AppModel.shared
        var c: [String: (AppModel) -> Bool] = [:]
        // Screen 16: the chips, the lines, the section caption, the top Edit. Live only while that screen is on top.
        for chip in MailboxesModel.chips(m, picked: st.picked) {
            c[chip.ax] = { _ in guard st.mode == .mailboxes else { return false }; st.chip(chip.id); return true }
        }
        for row in MailboxesModel.mailboxes(m, hidden: st.hidden, editing: st.editing) + MailboxesModel.labels() + MailboxesModel.smartFolders(m) {
            c[row.ax] = { _ in guard st.mode == .mailboxes else { return false }; return st.tap(row) }
        }
        c["\(ax).edit"] = { _ in guard st.mode == .mailboxes else { return false }; st.toggleEditing(); return true }
        c["\(ax).labels"] = { _ in guard PhoneRouter.shared.onMailboxes, st.mode == .mailboxes else { return false }; PhoneRouter.shared.openLabelsContacts(); return true }
        c["\(ax).settings"] = { _ in guard PhoneRouter.shared.onMailboxes else { return false }; PhoneRouter.shared.openSettings(); return true }
        // Screen 17: the ticks, All accounts, Show selected, Done.
        c["\(ax).accounts.all"] = { _ in guard st.mode == .accounts else { return false }; st.allAccounts(); return true }
        for a in PhoneAccounts.all(m) {
            c["\(ax).account.\(a.id).tick"] = { _ in guard st.mode == .accounts else { return false }; st.toggleAccount(a.id); return true }
        }
        c["\(ax).show-selected"] = { _ in guard st.mode == .accounts else { return false }; return st.showSelected() }
        c["\(ax).done"] = { _ in guard st.mode == .accounts else { return false }; st.leave(); return true }
        return c
    }
}

/// The `rows` answers, one function per region.
@MainActor
enum MailboxesPhoneProbe {
    private static let ax = MailboxesKeys.surface

    /// `iphone-mailboxes.title`: the word of the screen on top and its second line ("3 of 30 shown" on screen 17).
    static func title(_ m: AppModel) -> ControlRow {
        let st = MailboxesPhoneState.shared
        guard st.mode == .accounts else { return ["ax": "\(ax).title", "text": Words.text("Mailboxes"), "sub": ""] }
        let total = PhoneAccounts.all(m).count
        let n = st.picked.count
        return ["ax": "\(ax).title", "text": Words.text("Accounts"), "sub": MailboxesScope.shown(n == 0 ? total : n, of: total)]
    }

    /// `iphone-mailboxes.state`: which screen, Edit, the ticked accounts (sorted), the hidden mailboxes (sorted).
    static func state(_ m: AppModel) -> ControlRow {
        let st = MailboxesPhoneState.shared
        return ["ax": "\(ax).state", "mode": st.mode.rawValue, "editing": st.editing, "picked": st.picked.sorted(), "hidden": st.hidden.sorted()]
    }

    /// `iphone-mailboxes.chips`: each chip as drawn; an account chip carries the mark's name, colour and icon (the Mac's rule, PhoneAccount).
    static func chips(_ m: AppModel) -> [ControlRow] {
        MailboxesModel.chips(m, picked: MailboxesPhoneState.shared.picked).map { c in
            var row: ControlRow = ["ax": c.ax, "id": c.id, "title": c.title, "on": c.on]
            if let a = c.account { row["mark_label"] = a.markLabel; row["mark_colour"] = a.colour; row["mark_icon"] = a.markIcon; row["mark_attention"] = a.needsAttention }
            return row
        }
    }

    /// `iphone-mailboxes.rows`: the lines of screen 16 in the order drawn (Outbox first); `count` only where a number is drawn.
    static func rows(_ m: AppModel) -> [ControlRow] {
        let st = MailboxesPhoneState.shared
        let all = MailboxesModel.mailboxes(m, hidden: st.hidden, editing: st.editing) + MailboxesModel.labels() + MailboxesModel.smartFolders(m) + MailboxesModel.doors
        return all.map { r in
            var row: ControlRow = ["ax": r.ax, "kind": r.kind.rawValue, "key": r.key, "title": r.title, "symbol": r.symbol]
            if let n = r.count { row["count"] = n }
            if r.kind == .mailbox { row["hidden"] = st.hidden.contains(r.key) }
            return row
        }
    }

    /// `iphone-mailboxes.accounts`: every account, in the Mac's order, with its tick. The fields the seams checks read (`id`, `name`, `address`, `group`,
    /// `mark_label`, `mark_colour`, `mark_icon`, `picked`) are the ones this region always had; `line` is what screen 17 draws under the name.
    static func accounts(_ m: AppModel) -> [ControlRow] {
        let st = MailboxesPhoneState.shared
        let lines = Dictionary(MailboxesModel.accountLines(m, picked: st.picked).map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        return PhoneAccounts.all(m).enumerated().map { i, a in
            // Built field by field: one heterogeneous literal of this size is slow for the type checker (PhoneFrameProbe.state).
            var row: ControlRow = ["ax": "\(ax).account.\(i)", "id": a.id, "name": a.name, "address": a.address, "group": a.group ?? ""]
            row["mark_label"] = a.markLabel; row["mark_colour"] = a.colour; row["mark_icon"] = a.markIcon; row["mark_attention"] = a.needsAttention
            row["picked"] = st.picked.contains(a.id); row["line"] = lines[a.id]?.sub ?? ""
            row["line_head"] = lines[a.id]?.head ?? ""; row["line_tail"] = lines[a.id]?.tail ?? ""
            return row
        }
    }

    /// `iphone-mailboxes.add-door`: whether the screen the "+" key of screen 17 opens is registered (the quick start part registers `iphone-add-account`).
    static func addDoor() -> ControlRow {
        ["ax": "\(ax).add-door", "surface": "iphone-add-account", "registered": PhoneRegistry.screen(surface: "iphone-add-account") != nil]
    }
}
