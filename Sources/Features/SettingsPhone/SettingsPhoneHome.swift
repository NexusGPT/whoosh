import SwiftUI

/// The home list (screen 52, the iOS 26 Settings pattern for this role): the large title and Done, then the three groups of the accepted drawing with the
/// Mac's icon tiles. The way out and the field "Find a setting" are the frame's keys (SettingsPhoneKeys); the field opens the finder, a text field
/// under the title that keeps the rows whose title holds what was typed. Paper-grey ground, white cards, glass only on Done, which floats.
struct SettingsPhoneHome: View {
    private let m = AppModel.shared
    private let state = SettingsPhoneState.shared
    @State private var session = AccountsSession.shared
    @State private var ai = AISetupStatus.shared
    @FocusState private var typing: Bool

    var body: some View {
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    // Frame 52: no parent link; "Done" is the top line's right act (an accent word, no capsule), then the title right under it.
                    PhoneTopLine(surface: SettingsPhoneKeys.surface, acts: [PhoneTopAct(id: "iphone-settings.done", word: "Done", emphasized: true) { state.close(m) }])
                    Text(SettingsPhoneWords.title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label)
                        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s2)
                        .padding(.bottom, SettingsPhoneMetrics.titleBottom)
                        .accessibilityAddTraits(.isHeader).accessibilityIdentifier("iphone-settings.title")
                    VStack(alignment: .leading, spacing: 0) {
                        if state.finding { finder }
                        if state.finding { found } else { groups }
                    }
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneDuoTopBand(SettingsPhoneKeys.surface + ".home", ground: PhoneGround.grouped)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
        }
        .task { ai.refresh(); session.reload() }
        .onChange(of: state.finding) { _, now in typing = now }
        .phoneBarHidden()
    }

    private var groups: some View {
        ForEach(SettingsPhoneGroup.all) { g in
            SettingsPhoneCard {
                ForEach(g.items) { item in
                    row(item)
                    if item != g.items.last { SettingsPhoneDivider() }
                }
            }
        }
    }

    /// The rows that match, in the list's order, in one card; the sentence "No setting matches that." when none does.
    @ViewBuilder private var found: some View {
        let items = SettingsPhoneGroup.items.filter { SettingsPhoneFacts.matches($0, state.query) }
        if items.isEmpty {
            SettingsPhoneNote(text: SettingsPhoneWords.noMatch).accessibilityIdentifier("iphone-settings.find.none")
        } else {
            SettingsPhoneCard {
                ForEach(items) { item in
                    row(item)
                    if item != items.last { SettingsPhoneDivider() }
                }
            }
        }
    }

    private func row(_ item: SettingsPhoneItem) -> some View {
        SettingsPhoneRow(symbol: item.symbol, title: item.title, ax: "iphone-settings.row.\(item.id)",
                         value: SettingsPhoneFacts.value(item, m), attention: SettingsPhoneFacts.attention(item, m)) { _ = item.open(state) }
    }

    /// The finder: a field on the grouped ground, with the word that closes it.
    private var finder: some View {
        HStack(spacing: WhooshSpacing.s12) {
            HStack(spacing: WhooshSpacing.s8) {
                Image(systemName: "magnifyingglass").font(.system(size: PhoneType.body.size)).foregroundStyle(WhooshPalette.tertiaryLabel).accessibilityHidden(true)
                TextField(SettingsPhoneWords.findSetting, text: Binding(get: { state.query }, set: { state.query = $0 }))
                    .phoneText(PhoneType.body).focused($typing).submitLabel(.search).whooshAx("iphone-settings.find")
                    #if os(iOS)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    #endif
            }
            .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.roundButton)
            .background(Capsule().fill(PhoneGround.card))
            Button { state.closeFinder() } label: {
                Text(SettingsPhoneWords.cancel).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.accent).frame(minHeight: PhoneMetrics.roundButton)
            }
            .buttonStyle(PressStyle()).whooshAx("iphone-settings.find.cancel")
        }
        .padding(.horizontal, PhoneMetrics.gutter)
        .onAppear { typing = true }
    }
}
