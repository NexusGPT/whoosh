import SwiftUI

/// Unit PP1: the provider's parts of the add-account card (WelcomeAddCard.swift, at its 252 lines: its own lines only call these). The found line
/// (the lead's drawing P1a, P1b: the provider's mark, its name, "Change" at the end), the sheet "Mail provider" (P1c) and the hint under the
/// password field. The marks are the Mac's own (MarkChip, AddAccountChip.swift; the owner's rule of 18 Nov), at the
/// phone's account mark size on a line (PhoneMetrics.accountMarkLine, PhoneMarks.swift:45): no new drawing, no colour typed here.

/// The found line, on its own line: the mark, the provider's word, "Change" at its end; nothing while no provider is named.
struct WelcomeAddProviderLine: View {
    let model: AddAccountModel
    let prefix: String

    var body: some View {
        if let words = WelcomeProviderPick.shared.lineWords(model), let k = WelcomeProviderPick.shared.kind(model) {
            HStack(spacing: WhooshSpacing.s8) {
                MarkChip(kind: k == .unknown ? nil : k, glyph: "envelope", diameter: PhoneMetrics.accountMarkLine.points)   // "Another provider": the plain envelope
                Text(words).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.label).lineLimit(1).accessibilityIdentifier("\(prefix).add.provider.words")
                Spacer(minLength: WhooshSpacing.s8)
                Button { WelcomeProviderPick.shared.open() } label: {
                    Text(Words.text("Change")).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.selection)
                }
                .buttonStyle(.plain).accessibilityIdentifier("\(prefix).add.provider.change")
            }
            .padding(.bottom, WelcomeMetrics.addHintGap)
            .accessibilityElement(children: .contain).accessibilityIdentifier("\(prefix).add.provider")
        }
    }
}

/// Under the password field: the Keychain line, or for Google with no sign-in block the drawing's P3c hint and Google's own page.
struct WelcomeAddPasswordHint: View {
    let model: AddAccountModel
    let prefix: String
    @Environment(\.openURL) private var openURL

    var body: some View {
        Group {
            if WelcomeProviderPick.shared.googleField(model), let g = AddAccountProvider.of(host: "imap.gmail.com", address: "") {
                VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                    Text(Words.text("Google asks for an app password.")).phoneText(WelcomeMetrics.addHint).foregroundStyle(WhooshPalette.secondaryLabel)
                        .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("\(prefix).add.provider.google-hint")
                    Button { model.openURL = { openURL($0) }; _ = model.open(link: g.link) } label: {   // the system browser (AddAccountActions.swift `open(link:)`), never a web view
                        Text(g.linkWords).phoneText(WelcomeMetrics.addHint, emphasized: true).foregroundStyle(WhooshPalette.selection)
                    }
                    .buttonStyle(.plain).accessibilityIdentifier("\(prefix).add.provider.google-link")
                }
            } else {
                Text(WelcomePhoneWords.keychain).phoneText(WelcomeMetrics.addHint).foregroundStyle(WhooshPalette.secondaryLabel)
                    .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("\(prefix).add.keychain")
            }
        }
        .padding(.bottom, WelcomeMetrics.addHintGap)
    }
}

/// The sheet "Mail provider" (P1c): six rows, each its mark and name, a tick on the kind in force; "Type my address instead" while a pick stands.
struct WelcomeProviderSheet: View {
    let model: AddAccountModel
    let prefix: String
    @Environment(\.displayScale) private var displayScale

    var body: some View {
        VStack(spacing: 0) {
            Text(Words.text("Mail provider")).phoneText(SwipeMetrics.sheetTitle).foregroundStyle(WhooshPalette.label)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, SwipeMetrics.sheetSide).padding(.top, WhooshSpacing.s24).padding(.bottom, WhooshSpacing.s8)
            ForEach(WelcomeProviderPick.rows, id: \.0) { row in
                Button { WelcomeProviderPick.shared.pick(row.0) } label: {
                    HStack(spacing: WhooshSpacing.s14) {
                        MarkChip(kind: row.0 == .unknown ? nil : row.0, glyph: "envelope", diameter: PhoneMetrics.accountMarkLine.points)
                        Text(Words.text(row.1)).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                        Spacer(minLength: WhooshSpacing.s8)
                        if row.0 == WelcomeProviderPick.shared.kind(model) ?? .unknown {
                            Image(systemName: "checkmark").font(.system(size: PhoneType.body.size, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.selection)
                        }
                    }
                    .padding(.horizontal, SwipeMetrics.sheetSide).frame(height: SwipeMetrics.sheetRow).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityIdentifier("\(prefix).add.provider.row.\(row.0.rawValue)")
                Rectangle().fill(WhooshPalette.separator).frame(height: 1 / displayScale)
            }
            if AddAccountProviderPick.shared.picked != nil {
                Button { WelcomeProviderPick.shared.byAddress() } label: {
                    Text(Words.text("Type my address instead")).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.selection)
                        .frame(maxWidth: .infinity).frame(height: SwipeMetrics.sheetRow).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityIdentifier("\(prefix).add.provider.by-address")
            }
            Spacer(minLength: 0)
        }
        .background(PhoneGround.grouped.ignoresSafeArea())
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .accessibilityElement(children: .contain).accessibilityIdentifier("\(prefix).add.provider.sheet")
    }
}

extension View {
    /// The card carries the sheet (the frame's guarded sheet, PhoneSheetGuard.swift): open while `WelcomeProviderPick.sheetOpen`.
    func welcomeProviderSheet(model: AddAccountModel, prefix: String) -> some View {
        phoneSheet(isPresented: Binding(get: { WelcomeProviderPick.shared.sheetOpen }, set: { if !$0 { WelcomeProviderPick.shared.close() } })) {
            WelcomeProviderSheet(model: model, prefix: prefix)
        }
    }
}
