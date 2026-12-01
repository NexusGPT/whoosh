import SwiftUI

/// One row of the home list (screen 52): a page of this part or one of the four screens of SettingsAIPhone. The row's id word is the page's word,
/// or the AI screen's own (`decisions`, `agents`, `replies`, `search`): `iphone-settings.row.<word>`.
enum SettingsPhoneItem: Hashable, Identifiable {
    case page(SettingsPhonePage)
    case door(SettingsAIPhoneRoot)

    var id: String {
        switch self { case .page(let p): return p.rawValue; case .door(let r): return r.rawValue }
    }

    @MainActor var title: String {
        switch self { case .page(let p): return p.title; case .door(let r): return SettingsAIPhoneWords.hubTitle(r) }
    }

    var symbol: String {
        switch self {
        case .page(let p): return p.symbol
        case .door(let r):
            switch r {
            case .decisions: return SettingsPane.decisions.symbol
            case .agents: return SettingsPane.ai.symbol
            case .replies: return SettingsPane.replies.symbol
            case .search: return "magnifyingglass"
            }
        }
    }

    var isDoor: Bool { if case .door = self { return true }; return false }

    /// The press: a page pushes, a door opens the settingsai part's screen through its one door (false when the router refused it).
    @MainActor @discardableResult func open(_ state: SettingsPhoneState) -> Bool {
        switch self {
        case .page(let p): state.open(p); return true
        case .door(let r): return SettingsAIPhoneDoors.open(r)
        }
    }
}

/// The home list's groups, as the accepted drawing groups them: Accounts and Notifications · the four AI screens and Swipes · Devices, General, About.
struct SettingsPhoneGroup: Identifiable {
    let id: String
    let items: [SettingsPhoneItem]
    static let all = [
        SettingsPhoneGroup(id: "mail", items: [.page(.accounts), .page(.notifications)]),
        SettingsPhoneGroup(id: "ai", items: [.door(.decisions), .door(.agents), .door(.replies), .door(.search), .page(.swipes)]),
        SettingsPhoneGroup(id: "general", items: [.page(.sync), .page(.general), .page(.about)]),
    ]
    static var items: [SettingsPhoneItem] { all.flatMap(\.items) }
}

/// What a row says at its right edge and whether it carries the amber dot: one read for the home list and for the probe.
@MainActor
enum SettingsPhoneFacts {
    static func value(_ item: SettingsPhoneItem, _ m: AppModel) -> String {
        switch item {
        case .door(let r): return SettingsAIPhoneWords.hubValue(r, m)
        case .page(let p):
            switch p {
            case .accounts: return "\(AccountsSession.shared.accounts.count)"
            #if os(iOS)
            case .notifications: return NoticeLive.status == "denied" ? Words.text("Off") : SettingsPhoneWords.iphoneSettings   // unit N1b: where the line goes
            #endif
            case .sync:
                let r = SettingsPhoneSync.read(m)
                return r.phase == .inSync || r.phase == .failing ? r.device : (r.phase == .waiting ? SettingsPhoneWords.notSyncedYet : "")
            default: return ""
            }
        }
    }

    static func attention(_ item: SettingsPhoneItem, _ m: AppModel) -> Bool {
        switch item {
        case .door(let r): return SettingsAIPhoneWords.hubAttention(r, m)
        case .page(let p):
            let s = AccountsSession.shared
            switch p {
            case .sync: return SettingsPhoneSync.read(m).phase == .failing
            case .accounts: return s.accounts.contains { SettingsPhoneAccounts.failing($0, s) }
            default: return false
            }
        }
    }

    /// The rows the finder keeps: the title holds what was typed, letters and accents alike.
    static func matches(_ item: SettingsPhoneItem, _ query: String) -> Bool {
        let q = query.trimmingCharacters(in: .whitespaces)
        return q.isEmpty || item.title.range(of: q, options: [.caseInsensitive, .diacriticInsensitive]) != nil
    }
}
