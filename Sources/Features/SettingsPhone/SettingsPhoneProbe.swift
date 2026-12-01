import Foundation

/// The `rows` answers: the same facts the screen draws, in the order it draws them (the way InboxPhoneProbe does for the inbox).
/// ax ids follow `<surface>.<region>[.<element>...][.<index>]`; the same ids name the real controls. The pages' rows are in SettingsPhoneProbeMore.
@MainActor
enum SettingsPhoneProbe {
    static func nav(_ m: AppModel) -> [ControlRow] {
        let s = SettingsPhoneState.shared
        return [["ax": "iphone-settings.nav", "page": s.current?.rawValue ?? "home", "depth": s.path.count,
                 "open": m.overlay == "iphone-settings" || m.surface == "iphone-settings", "finding": s.finding, "account": s.accountId,
                 "open_choice": s.openChoice, "editing": s.editing, "query": s.query, "tried": s.swipeTried]]
    }

    static func title(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings.title", "text": SettingsPhoneWords.title, "language": Words.current]]
    }

    /// Home: the rows of the list, group by group (every row the list draws; a finder narrows what is DRAWN, not this list).
    static func pages(_ m: AppModel) -> [ControlRow] {
        var i = 0
        var out: [ControlRow] = []
        for g in SettingsPhoneGroup.all {
            for item in g.items {
                out.append(["ax": "iphone-settings.row.\(item.id)", "id": item.id, "group": g.id, "title": item.title,
                            "value": SettingsPhoneFacts.value(item, m), "attention": SettingsPhoneFacts.attention(item, m), "index": i,
                            "door": item.isDoor])
                i += 1
            }
        }
        return out
    }

    /// The finder: whether it is open, what was typed, which rows it keeps (their id words), and the sentence when it keeps none.
    static func find(_ m: AppModel) -> [ControlRow] {
        let s = SettingsPhoneState.shared
        let kept = SettingsPhoneGroup.items.filter { SettingsPhoneFacts.matches($0, s.query) }
        return [["ax": "iphone-settings.find", "open": s.finding, "query": s.query, "kept": kept.map(\.id).joined(separator: ","),
                 "count": kept.count, "none": kept.isEmpty ? SettingsPhoneWords.noMatch : "", "placeholder": SettingsPhoneWords.findSetting]]
    }

    /// Devices: the line, the Mac's name, the age of the last sync in seconds, the reason, whether the Mac is paired, how often Sync now ran.
    static func sync(_ m: AppModel) -> [ControlRow] {
        let r = SettingsPhoneSync.read(m)
        let now = SettingsPhoneSync.nowMs()
        return [["ax": "iphone-settings.sync", "line": SettingsPhoneSync.line(r), "device": r.device,
                 "age_s": r.age(nowMs: now).map { Double($0) } ?? -1.0, "time": SettingsPhoneSync.detail(r),
                 "state": r.phase.rawValue, "reason": r.reason, "paired": r.phase != .unpaired, "retry": r.retry,
                 "retries": SettingsPhoneState.shared.retries, "sync_now": r.phase != .unpaired,
                 "this_symbol": "iphone", "mac_symbol": r.phase == .unpaired ? "" : "laptopcomputer"]]
    }

    /// Accounts: one row per account in the Mac's order, then the add-account row (its door, whether a part registered the screen, the calls).
    static func accounts(_ m: AppModel) -> [ControlRow] {
        let s = AccountsSession.shared
        var out: [ControlRow] = SettingsPhoneAccounts.ordered(s).enumerated().map { i, a in
            let mark = SettingsPhoneAccounts.mark(a, s)
            return ["ax": "iphone-settings.accounts.row.\(i)", "id": a.id, "name": a.name, "address": a.address, "group": a.group ?? "",
                    "state": SettingsPhoneAccounts.serviceState(a, s).words, "failing": SettingsPhoneAccounts.failing(a, s),
                    "mark_label": a.name, "mark_colour": a.colour, "mark_icon": mark.markIcon, "mark_attention": mark.needsAttention,
                    "order": i]
        }
        let add = SettingsPhoneAddAccount.shared
        out.append(["ax": SettingsPhoneAddAccount.ax, "title": SettingsPhoneWords.addAccount, "offered": SettingsPhoneAddAccount.offered,
                    "calls": add.calls, "opened": add.opened, "editing": SettingsPhoneState.shared.editing, "rereads": SettingsPhoneLive.shared.rereads, "edit_word": SettingsPhoneWords.edit, "count": s.accounts.count, "empty": s.accounts.isEmpty ? SettingsPhoneWords.noAccount : ""])
        return out
    }

    /// One account (screen 54): its facts, its two switches, and the review (which account it names, its sentence) while it is open.
    static func account(_ m: AppModel) -> [ControlRow] {
        let s = AccountsSession.shared
        guard let a = s.entry(SettingsPhoneState.shared.accountId) else { return [] }
        var row: ControlRow = ["ax": "iphone-settings.account", "id": a.id, "name": a.name, "address": a.address,
                               "state": SettingsPhoneAccounts.stateWords(a, s), "failing": SettingsPhoneAccounts.failing(a, s), "sign_in_offered": SettingsPhoneAccounts.failing(a, s),
                               "paused": a.paused, "banners": !s.isMuted(a.id), "remove_title": SettingsPhoneWords.removeFromPhone,
                               "reviewing": s.removing == a.id, "signature": a.signature, "signature_draft": s.signatureDrafts[a.id] ?? "",
                               "signature_title": SettingsPhoneWords.signature, "colour": a.colour, "colours": SettingsPhoneAccounts.palette(s, own: a.colour), "servers_title": SettingsPhoneWords.serversTitle,
                               "servers_line": SettingsPhoneAccounts.serversLine(a, s), "top_back": SettingsPhoneWords.accounts, "by_kind_title": SettingsPhoneWords.notifications, "by_kind_value": SettingsPhoneWords.byKind]
        if s.removing == a.id { row["review_name"] = a.name + " · " + a.address; row["review_line"] = SettingsPhoneAccountActs.sentence(a) }
        return [row]
    }

    static func language(_ m: AppModel) -> [ControlRow] {
        let picked = GeneralStore.shared.language
        return SettingsPhoneLanguagePage.choices.map { c in
            ["ax": "iphone-settings.language.\(c.code)", "code": c.code, "name": c.name, "on": c.code == picked]
        }
    }

    static func appearance(_ m: AppModel) -> [ControlRow] {
        let picked = GeneralStore.shared.appearance
        return GeneralStore.Appearance.allCases.map { a in
            ["ax": "iphone-settings.appearance.\(a.rawValue)", "id": a.rawValue, "title": SettingsPhoneWords.theme(a.rawValue), "on": a == picked]
        }
    }
}
