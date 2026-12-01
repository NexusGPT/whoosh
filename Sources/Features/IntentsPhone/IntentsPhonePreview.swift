#if os(iOS)
import SwiftUI
import AppIntents

/// What the app declares to Siri and the Shortcuts app, read from the intents' own declarations, never typed a second time: the title and the description of
/// `SearchMailIntent` and `NewMessageIntent`, the words of each parameter summary and the parameter's own title (`IntentsPhoneSummary`, one source with the
/// `Summary(...)` and the `@Parameter(title:)` literals), the Focus filter's own title and description, and the accounts through the one account directory.
/// Drawing 72 (the first card: the app's name and its acts; the last card: the Focus filter).
@MainActor
enum IntentsPhoneDeclared {
    struct Act: Hashable { let title: String; let detail: String; let lead: String; let token: String; let symbol: String }
    static var current: [Act]?

    static var acts: [Act] {
        [Act(title: String(localized: SearchMailIntent.title), detail: String(localized: SearchMailIntent.description.descriptionText),
             lead: String(localized: IntentsPhoneSummary.searchLead), token: String(localized: IntentsPhoneSummary.searchToken), symbol: "magnifyingglass"),
         Act(title: String(localized: NewMessageIntent.title), detail: String(localized: NewMessageIntent.description.descriptionText),
             lead: String(localized: IntentsPhoneSummary.messageLead), token: String(localized: IntentsPhoneSummary.messageToken), symbol: "square.and.pencil")]
    }

    /// The Focus filter as the system lists it: its title and the accounts it lets notify on ONE line (the store's choice). Every account
    /// chosen, or none chosen (then every account notifies), reads the catalogue's "All accounts"; else the first two names, and for more "+N more".
    struct Focus: Hashable { let title: String; let accounts: String }
    static var focus: Focus {
        let all = IntentsPhoneAccounts.all()
        let chosen = Set(IntentsFocusStore.shared.accountIds)
        let named = chosen.isEmpty ? all : all.filter { chosen.contains($0.id) }
        var value = Words.text("All accounts")
        if named.count < all.count {
            value = named.prefix(2).map(\.name).joined(separator: ", ")
            if named.count > 2 { value += " " + Words.text("+%lld more", named.count - 2) }
        }
        return Focus(title: String(localized: WhooshFocusFilter.title), accounts: value)
    }
}

/// Drawing 72's pieces in the board's numbers (kit.css `.sact`, `.scard`), each with its css line; colours are the palette's.
enum IntentsPhoneMetrics {
    static let actHeight: CGFloat = 44          // `.sact{height:44px}`
    static let actRadius: CGFloat = 12          // `.sact{border-radius:12px}`
    static let actGlyph: CGFloat = 20           // `.sact svg{width:20px;height:20px}`
    static let actPadH: CGFloat = 12            // `.sact{padding:0 12px}`
    static let actGap: CGFloat = 10             // `.sact{gap:10px}`
    static let tokenRadius: CGFloat = 7         // `.sact u{border-radius:7px}`
    static let tokenPadH: CGFloat = 8           // `.sact u{padding:2px 8px}`
    static let tokenPadV: CGFloat = 2           // `.sact u{padding:2px 8px}`
    static let cardPadV: CGFloat = 12           // `.scard{padding:12px 14px}`
    static let cardPadH: CGFloat = 14           // `.scard{padding:12px 14px}`
    static let markSize: CGFloat = 28           // `aicon(28)` in the head of screen 72
}

/// One act of the card: the sign, the act's words, and its parameter as a token on the accent's tint ground (`.s1 .sact u`).
struct IntentsPhoneActTile: View {
    let act: IntentsPhoneDeclared.Act
    var body: some View {
        HStack(spacing: IntentsPhoneMetrics.actGap) {
            Image(systemName: act.symbol).font(.system(size: IntentsPhoneMetrics.actGlyph)).foregroundStyle(WhooshPalette.accent)
            Text(act.lead).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.label).lineLimit(1)
            Text(act.token).phoneText(PhoneType.callout, emphasized: true).foregroundStyle(WhooshPalette.accent).lineLimit(1).fixedSize()
                .padding(.horizontal, IntentsPhoneMetrics.tokenPadH).padding(.vertical, IntentsPhoneMetrics.tokenPadV)
                .background(WhooshPalette.mine, in: RoundedRectangle(cornerRadius: IntentsPhoneMetrics.tokenRadius, style: .continuous))
            Spacer(minLength: 0)
        }
        .padding(.horizontal, IntentsPhoneMetrics.actPadH)
        .frame(maxWidth: .infinity, minHeight: IntentsPhoneMetrics.actHeight, alignment: .leading)
        .background(PhoneGround.grouped, in: RoundedRectangle(cornerRadius: IntentsPhoneMetrics.actRadius, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityLabel(act.title)
        .accessibilityHint(act.detail)
    }
}

/// Drawing 72's Siri and Shortcuts and Focus cards: "Whoosh, 2 acts" with one tile per act, then the Focus filter with its accounts. A test-only page
/// (the previews part's home; no control of the app opens it), drawn from `IntentsPhoneDeclared`.
struct IntentsPhonePreview: View {
    @State private var acts = IntentsPhoneDeclared.acts
    @State private var focus = IntentsPhoneDeclared.focus
    let backId: String

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                Button { PhoneTouchRecord.acted(); AppModel.shared.overlay = nil } label: {
                    HStack(spacing: WhooshSpacing.s4) { Image(systemName: "chevron.left"); Text(Words.text("Back")) }.foregroundStyle(WhooshPalette.accent)
                }
                .accessibilityIdentifier(backId)
                .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s8)
                PhoneSectionTitle(Words.text("Siri and Shortcuts"), caps: true)
                PhoneGroupCard {
                    VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                        HStack(spacing: WhooshSpacing.s8) {
                            if let icon = WelcomeAppIcon.image {
                                icon.resizable().interpolation(.high).aspectRatio(contentMode: .fill)
                                    .frame(width: IntentsPhoneMetrics.markSize, height: IntentsPhoneMetrics.markSize)
                                    .clipShape(RoundedRectangle(cornerRadius: IntentsPhoneMetrics.markSize * WelcomeMetrics.iconRadiusShare, style: .continuous))
                                    .whooshAx("iphone-outside-siri.preview.icon")
                            }
                            Text("Whoosh").phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                            Spacer()
                            Text(Words.text("%lld acts", acts.count)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                        }
                        ForEach(acts, id: \.self) { IntentsPhoneActTile(act: $0) }
                    }
                    .padding(.horizontal, IntentsPhoneMetrics.cardPadH).padding(.vertical, IntentsPhoneMetrics.cardPadV)
                }
                PhoneSectionTitle(Words.text("Focus"), caps: true)
                PhoneGroupCard {
                    HStack(spacing: IntentsPhoneMetrics.actGap) {
                        Image(systemName: "moon").font(.system(size: IntentsPhoneMetrics.actGlyph)).foregroundStyle(WhooshSystemHue.indigo)
                        Text(focus.title).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                        Spacer(minLength: WhooshSpacing.s12)
                        Text(focus.accounts).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.label)
                            .lineLimit(1).truncationMode(.tail).whooshAx("iphone-outside-siri.preview.accounts")
                    }
                    .padding(.horizontal, IntentsPhoneMetrics.cardPadH).padding(.vertical, IntentsPhoneMetrics.cardPadV)
                }
            }
            .padding(.top, PhoneMetrics.gutter)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(PhoneGround.grouped)
        .onAppear { focus = IntentsPhoneDeclared.focus; IntentsPhoneDeclared.current = acts }
        .onDisappear { IntentsPhoneDeclared.current = nil }
    }
}
#endif
