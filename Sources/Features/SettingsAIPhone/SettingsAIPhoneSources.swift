import SwiftUI

/// What a folder's line says (screen 61): only what the sync state carries. A folder the core syncs is "on this iPhone"; any other state says its own
/// word, from the catalogue. The engine has no field for where a folder is read from, so no device is named.
enum SAISourceWhere: String {
    case phone = "this-iphone", notSynced = "not-synced", gone, failed

    static func of(_ s: ReplySource) -> SAISourceWhere {
        switch s.progress {
        case .syncing, .upToDate: return .phone
        case .notStarted: return .notSynced
        case .failed: return .failed
        case .gone: return .gone
        }
    }

    /// A folder draws its switch while the phone reads it, or while it is on (so it can be turned off); a folder the phone does not sync and that is
    /// off has nothing to switch on: no switch, its state in words.
    static func switchable(_ s: ReplySource) -> Bool { of(s) == .phone || s.enabled }

    @MainActor var words: String {
        switch self {
        case .phone: return SettingsAIPhoneWords.onThisPhone
        case .notSynced: return SettingsPhoneWords.notSyncedYet
        case .gone: return RepliesWords.goneLine
        case .failed: return RepliesWords.progress(.failed(reasonWords: ""))   // the Mac's own word for a failed sync; its function does not read the reason
        }
    }
}

/// Screen 61, Sources (drawing 61): for each account its folders, each a 57 point line with where it is read from and its switch; a folder the phone
/// does not sync and that is off draws no switch (it cannot be read): its state words stand at the right in the second ink. Then the calendars,
/// each with its tile and switch.
struct SettingsAIPhoneSources: View {
    @State private var store = RepliesStore.shared
    private let P = "iphone-settings-ai.sources"

    var body: some View {
        let s = store.sources
        SAIPage(title: RepliesPage.sources.title, titleAx: P + ".title") {
            if s.accounts.isEmpty { SAINote(text: RepliesWords.noAccount).accessibilityIdentifier(P + ".no-account") }
            ForEach(s.accounts, id: \.accountId) { a in
                SAISection(title: name(a.accountId))
                SettingsPhoneCard {
                    ForEach(Array(a.folders.enumerated()), id: \.offset) { i, f in
                        folder(a.accountId, i, f)
                    }
                }
            }
            SAISection(title: RepliesWords.calendars)
            SettingsPhoneCard {
                if s.calendars.isEmpty { SAILineBody(title: RepliesWords.noCalendar).accessibilityElement(children: .combine).accessibilityIdentifier(P + ".calendars.none") }
                ForEach(Array(s.calendars.enumerated()), id: \.offset) { i, c in
                    SAIToggleRow(ax: P + ".calendar." + c.calendarId, title: c.name, sub: c.accountLabel, sign: "calendar", on: c.enabled, hair: i > 0) {
                        SettingsAIPhoneActs.toggleCalendar(c)
                    }
                }
            }
            if let why = store.error { SAINote(text: why).accessibilityIdentifier(P + ".error") }
        }
        .task { store.load() }
        .accessibilityIdentifier(P)
    }

    @ViewBuilder private func folder(_ account: String, _ i: Int, _ f: ReplySource) -> some View {
        let w = SAISourceWhere.of(f)
        let ax = P + ".account.\(account).folder.\(i)"
        if SAISourceWhere.switchable(f) {
            SAIToggleRow(ax: ax, title: RepliesWords.folderName(f.source), sub: w.words, on: f.enabled, hair: i > 0) { SettingsAIPhoneActs.toggleSource(f) }
        } else {
            SAILineBody(title: RepliesWords.folderName(f.source), trail: .value(w.words))
                .saiHair(i > 0).accessibilityElement(children: .combine).whooshAx(ax)
        }
    }

    /// The account's name as the phone's accounts list gives it (the account id when the list does not know it).
    private func name(_ id: String) -> String { AccountsSession.shared.accounts.first { $0.id == id }?.name ?? id }
}
