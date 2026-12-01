import SwiftUI

/// The accounts in the order the Mac lists them (its groups, then the core's order inside each group). One read for the page, the
/// probe rows and the taps: the order the owner sees is the order the check reads.
@MainActor
enum SettingsPhoneAccounts {
    static func ordered(_ s: AccountsSession) -> [AccountEntry] { s.sections.flatMap(\.accounts) }

    /// The state in words: the sign-in ask, a pause, or the sync line the Mac's row shows.
    static func stateWords(_ a: AccountEntry, _ s: AccountsSession) -> String {
        if failing(a, s) { return AccountsWords.signInAgain }
        if a.paused { return AccountsWords.paused }
        return s.syncLine(a.id)
    }
    static func failing(_ a: AccountEntry, _ s: AccountsSession) -> Bool { s.state(a.id)?.lastError != nil }

    /// Moves an account one place inside its group: the core's `reorderAccounts` with the full list, the two neighbours swapped.
    /// False for the first or last of a group (nothing to swap with).
    static func move(_ id: String, by step: Int, _ s: AccountsSession) -> Bool {
        let all = s.accounts
        let shown = ordered(s)
        guard let i = shown.firstIndex(where: { $0.id == id }), shown.indices.contains(i + step), shown[i + step].group == shown[i].group,
              let a = all.firstIndex(where: { $0.id == id }), let b = all.firstIndex(where: { $0.id == shown[i + step].id }) else { return false }
        var ids = all.map(\.id)
        ids.swapAt(a, b)
        let ok = AppModel.shared.perform(.reorderAccounts(ids: ids))
        s.reload()
        return ok
    }

    /// "Gmail · Connected": the provider word and the state's words (the Mac's), one line.
    static func serversLine(_ a: AccountEntry, _ s: AccountsSession) -> String { a.provider + " · " + serviceState(a, s).words }
    static func hexId(_ hex: String) -> String { hex.trimmingCharacters(in: CharacterSet(charactersIn: "#")) }

    /// The state at the right of an account's line: the Mac's own service-state words (ServiceStatus.swift:39 Connected, Needs sign-in, Paused,
    /// Cannot reach the server), read from the same account state; the amber dot stands before a state that needs the person.
    static func serviceState(_ a: AccountEntry, _ s: AccountsSession) -> ServiceState { ServiceState.of(paused: a.paused, sync: s.state(a.id)) }

    /// The colour dots of the account page: the accounts' own colours, as the Mac's picker lists them (AccountIconPicker.swift:13; its hue ordering is private to that Mac-only file, so the core's order stands), the account's colour first.
    static func palette(_ s: AccountsSession, own: String) -> [String] {
        var seen: [String] = []
        for a in s.accounts where !a.colour.isEmpty && !seen.contains(a.colour) { seen.append(a.colour) }
        let rest: [String] = seen.filter { $0 != own }
        return Array(([own] + rest).prefix(SettingsPhoneMetrics.colourDots))
    }

    /// The mark the inbox draws for this account (PhoneTile): the account's icon in a ring of its colour; dashed + orange dot = sign in again.
    static func mark(_ a: AccountEntry, _ s: AccountsSession) -> PhoneAccount {
        PhoneAccount(id: a.id, name: a.name, address: a.address, colour: a.colour, group: a.group, iconId: a.iconId, needsAttention: failing(a, s))
    }
}

/// Accounts (screen 53): every account with its mark, name, address and state in words. A row opens the account (screen 54). Under the list,
/// "Add account" opens the add-account screen of the quick start part: the phone adds and removes an account on its own, with no Mac.
struct SettingsPhoneAccountsPage: View {
    private let state = SettingsPhoneState.shared
    @State private var session = AccountsSession.shared

    var body: some View {
        let ordered = SettingsPhoneAccounts.ordered(session)
        SettingsPhoneFrame(title: SettingsPhoneWords.accounts, titleAx: "iphone-settings.accounts.title", onBack: { _ = state.back() },
                           acts: [PhoneTopAct(id: "iphone-settings.accounts.edit", word: state.editing ? "Done" : "Edit") { state.editing.toggle() }]) {
            // ONE card of accounts, as drawn (frame 53); the order is the Mac's (its groups, then the core's order inside each: `ordered`).
            SettingsPhoneCard {
                ForEach(Array(ordered.enumerated()), id: \.element.id) { index, a in
                    row(a, index: index)
                    if index < ordered.count - 1 { SettingsPhoneDivider() }
                }
            }
            if ordered.isEmpty { SettingsPhoneNote(text: SettingsPhoneWords.noAccount).accessibilityIdentifier("iphone-settings.accounts.empty") }
            SettingsPhoneCard {
                SettingsPhoneLine(ax: SettingsPhoneAddAccount.ax, title: SettingsPhoneWords.addAccount, tone: .link) { _ = SettingsPhoneAddAccount.shared.open() }
            }
        }
        .task { session.reload() }
        .onAppear { SettingsPhoneLive.shared.begin() }
        .onDisappear { SettingsPhoneLive.shared.end() }
    }

    /// The row's two move keys, shown in edit mode (a key on the first or last of a group has no neighbour and is not drawn).
    @ViewBuilder private func moves(_ a: AccountEntry, index: Int) -> some View {
        let shown = SettingsPhoneAccounts.ordered(session)
        HStack(spacing: 0) {
            if index > 0, shown[index - 1].group == a.group { moveKey("chevron.up", "up", a, index) }
            if index + 1 < shown.count, shown[index + 1].group == a.group { moveKey("chevron.down", "down", a, index) }
        }
    }

    private func moveKey(_ symbol: String, _ word: String, _ a: AccountEntry, _ index: Int) -> some View {
        Button { _ = SettingsPhoneAccounts.move(a.id, by: word == "up" ? -1 : 1, session) } label: {
            Image(systemName: symbol).font(.system(size: PhoneType.body.size, weight: .semibold)).foregroundStyle(WhooshPalette.accent)
                .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton)
        }
        .buttonStyle(PressStyle()).whooshAx("iphone-settings.accounts.row.\(index).\(word)")
    }

    private func row(_ a: AccountEntry, index: Int) -> some View {
        let failing = SettingsPhoneAccounts.failing(a, session)
        return HStack(spacing: 0) {
            Button { guard PhoneLinePress.allowed() else { return }; state.openAccount(a.id) } label: {
                HStack(spacing: WhooshSpacing.s12) {
                    PhoneAccountMark(account: SettingsPhoneAccounts.mark(a, session))
                    SettingsPhoneTwoLine(name: a.name) {
                        Text(a.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
                    }
                    Spacer(minLength: 0)
                    SettingsPhoneStateLine(text: SettingsPhoneAccounts.serviceState(a, session).words, warn: SettingsPhoneAccounts.serviceState(a, session) != .connected, style: .callout)
                    if !state.editing {
                        PhoneGroupChevron()
                    }
                }
                .padding(.leading, PhoneMetrics.gutter).padding(.trailing, state.editing ? 0 : PhoneMetrics.gutter)
                .settingsTwoLineRow().contentShape(Rectangle())
            }
            .buttonStyle(SettingsRowPress())
            .accessibilityElement(children: .combine)
            .accessibilityIdentifier("iphone-settings.accounts.row.\(index)")
            if state.editing { moves(a, index: index).padding(.trailing, WhooshSpacing.s4) }
        }
    }
}
