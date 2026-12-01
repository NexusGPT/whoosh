import SwiftUI

/// The searchphone lane's registration: the phone search screen's rows, clicks, keys and the surface it draws.
/// ax ids follow `<surface>.<region>[.<element>...][.<index>]` (checks/searchphone-check.py).
@MainActor
public enum SearchPhoneFeature: FeatureModule {
    public static let id = "searchphone"
    public static let surfaces: [String] = ["iphone-search"]
    static var s: SearchPhoneModel { .shared }
    static let slot = SurfaceSlot("iphone-search")

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] { SearchPhoneRows.all }

    /// The screen drawn for the surface word `iphone-search`; the inbox's pill shows it in place of the list (docs/lanes/searchphone.md "Hand-over").
    public static func view(for slot: SurfaceSlot) -> AnyView? {
        slot == Self.slot ? AnyView(SearchPhoneScreen()) : nil
    }

    /// While naming a smart folder the typed text goes to the name, not to the search field.
    public static func typeText(_ text: String, _ m: AppModel) -> Bool {
        guard s.active, s.naming else { return false }
        s.name += text
        return true
    }

    public static func keyBindings() -> [String: (AppModel) -> Bool] {
        [
            "Escape": { _ in
                guard s.active else { return false }
                if s.naming { return s.cancelNaming() }
                if s.moving { return s.closeMove() }
                if s.menu != nil { return s.closeMenu() }
                if s.filtersOpen { return s.toggleFilters() }
                return s.close()
            },
            "Enter": { _ in
                guard s.active, !s.naming else { return s.active && s.confirmName() }
                return s.submit()
            },
        ]
    }

    /// Every act has its drawn control, under the same id (docs/IPHONE-DIGEST.md: the verb `click` runs a registered act, never the drawn control):
    /// an act exists only while its control is on screen. The frame serves the keys (Cancel, Mailboxes, Compose, the field's focus); Filter and Save stand in
    /// the count line (the frame's column on the closed Duo).
    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        s.settle()      // text typed a moment ago has its rows before a click names one of them
        let column = SearchPhoneKeys.columnUp, up = s.keyboardUp, hasList = s.phase == .results || s.phase == .none
        var c: [String: (AppModel) -> Bool] = [
            "iphone-search.open": { _ in s.open() },
            "iphone-search.field.submit": { _ in s.active && s.submit() },
            "iphone-search.filter.menu.close": { _ in s.closeMenu() },
            "iphone-search.skeleton.hold": { _ in s.hold() },
            "iphone-search.skeleton.release": { _ in s.release() },
            "iphone-search.meaning.download": { _ in s.pressDoor() },
        ]
        // Cancel, Mailboxes, Compose and the field's focus are the frame's keys (`SearchPhoneKeys.set`: `iphone-search.key.*`), served by the frame; the clear
        // key is drawn by the frame's typing field under `iphone-search.find.clear`, and its act is this screen's
        if !s.text.isEmpty { c["iphone-search.find.clear"] = { _ in s.active && s.clearText() } }
        if hasList && !column {
            c["iphone-search.filter"] = { _ in s.toggleFilters() }
            if s.canSave { c["iphone-search.save"] = { _ in s.startSaving() } }
        }
        if s.naming {
            c["iphone-search.save.confirm"] = { _ in s.confirmName() }
            c["iphone-search.save.cancel"] = { _ in s.cancelNaming() }
        }
        if s.showsMore { c["iphone-search.more"] = { _ in s.toggleRest() } }
        if s.meaningLineVisible { c["iphone-search.meaning"] = { _ in s.revealNotice() } }      // the notice's own tap: the list brings it in whole
        if s.filtersOpen {
            c["iphone-search.filter.attachment"] = { _ in s.toggleAttachment() }
            for m in SearchPhoneMenu.allCases { c["iphone-search.filter.\(m.rawValue)"] = { _ in s.toggleMenu(m) } }
            for k in ["account", "sender", "date", "attachment"] { c["iphone-search.filter.\(k).clear"] = { _ in s.clearFilter(k) } }
        }
        if s.filters.domain != nil { c["iphone-search.filter.domain.clear"] = { _ in s.clearFilter("domain") } }
        if s.menu == .account {
            c["iphone-search.filter.account.all"] = { _ in s.setAccount(nil) }
            for a in PhoneAccounts.all(AppModel.shared) { c["iphone-search.filter.account.\(a.id)"] = { _ in s.setAccount(a.id) } }
        }
        if s.menu == .sender { for i in 0..<s.senderNames.count { c["iphone-search.filter.sender.\(i)"] = { _ in s.setSender(i) } } }
        if s.menu == .date { for month in SearchPhoneFilters.months { c["iphone-search.filter.date.\(month.lowercased())"] = { _ in s.setMonth(month) } } }
        for p in SearchPhoneRows.pills { c["iphone-search.pill.\(p.kind).remove"] = { _ in s.clearFilter(p.kind) } }
        if up && s.menu == nil && !s.naming && !s.moving { for i in s.suggestions.indices { c["iphone-search.suggest.\(i)"] = { _ in s.chooseSuggestion(i) } } }
        for i in s.commands.indices { c["iphone-search.commands.\(i)"] = { _ in s.runCommand(i) } }
        if s.moving {
            c["iphone-search.move.close"] = { _ in s.closeMove() }
            for i in PhoneAccounts.all(AppModel.shared).indices { c["iphone-search.move.\(i)"] = { _ in s.moveTo(i) } }
        }
        if s.showsNoMatch && s.filters.accountId != nil { c["iphone-search.everywhere"] = { _ in s.searchEveryAccount() } }
        if s.phase == .idle {
            for i in 0..<s.recents.count { c["iphone-search.recent.\(i)"] = { _ in s.useRecent(i) } }
            for i in s.folders.indices { c["iphone-search.folder.\(i)"] = { _ in s.useFolder(i) } }
            for i in s.idlePeople.indices { c["iphone-search.person.\(i)"] = { _ in s.usePerson(i) } }
        }
        for i in 0..<s.results.count { c["iphone-search.results.\(i)"] = { _ in s.openResult(i) } }
        return c
    }
}
