import SwiftUI

/// One account (screen 54): its mark, name, address and state in words; Pause syncing and Banners and sounds, the two settings the core keeps per
/// account; Sign in again when it needs one; Remove from this iPhone behind a review that names the account and what goes. The page is read from
/// the account's entry each time, so a removal leaves nothing stale on it.
struct SettingsPhoneAccountPage: View {
    private let m = AppModel.shared
    private let state = SettingsPhoneState.shared
    @State private var session = AccountsSession.shared

    var body: some View {
        let a = session.entry(state.accountId)
        SettingsPhoneFrame(title: a?.name ?? SettingsPhoneWords.accounts, titleAx: "iphone-settings.account.title", onBack: { _ = state.back() },
                           back: SettingsPhoneBack(words: SettingsPhoneWords.accounts, id: "iphone-settings.account.top-back") { _ = state.back() }, showsTitle: false) {
            if let a { content(a) } else { SettingsPhoneNote(text: SettingsPhoneWords.noAccount) }
        }
        .overlay { if let id = session.removing, let target = session.entry(id) { SettingsPhoneRemoveReview(account: target) } }
        .task { session.reload() }
        .onAppear { SettingsPhoneLive.shared.begin() }
        .onDisappear { SettingsPhoneLive.shared.end() }
    }

    @ViewBuilder private func content(_ a: AccountEntry) -> some View {
        let failing = SettingsPhoneAccounts.failing(a, session)
        VStack(spacing: 0) {
            SettingsPhoneCard {
            HStack(spacing: WhooshSpacing.s12) {
                EmblemMark(glyph: EmblemLibrary.resolve(a.iconId), colourHex: a.colour, size: .points(SettingsPhoneMetrics.headEmblem))
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {   // the identity block may shrink: the column never widens past the content width
                    Text(a.name).phoneText(PhoneType.title3).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Text(a.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                    if failing { SettingsPhoneStateLine(text: SettingsPhoneAccounts.stateWords(a, session), warn: true) }
                }
                Spacer(minLength: 0)
                // the dots keep the board's size and pitch and are never squeezed; the name and address take what is left and cut at their end
                colours(a).fixedSize().layoutPriority(1)
            }
            .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s14 + 0.5).frame(maxWidth: .infinity, alignment: .leading)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { SettingsPhoneBoxes.shared.setHead(top: $0.minY, height: $0.height)}
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .named(SettingsPhoneSpace.column)) } action: { SettingsPhoneBoxes.shared.setHeadSides(left: $0.minX, right: $0.maxX) }
            .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-settings.account.head")
        }
        }
        .padding(.top, SettingsPhoneMetrics.headLift).padding(.bottom, -SettingsPhoneMetrics.headLift)   // the card starts lower; what follows keeps its place
        SettingsPhoneCard {
            SettingsPhoneLine(ax: "iphone-settings.account.by-kind", title: SettingsPhoneWords.notifications, value: SettingsPhoneWords.byKind, chevron: true) { state.open(.notifications) }
        }
        SettingsPhoneSection(title: SettingsPhoneWords.signature)
        SettingsPhoneCard { SettingsPhoneSignature(account: a) }
        SettingsPhoneSection(title: SettingsPhoneWords.serversTitle)
        SettingsPhoneCard {
            // The state first, the provider under it, "Sign in again" at the right while it fails (frame 54). What the engine serves of the servers: nothing more.
            HStack(spacing: WhooshSpacing.s12) {
                VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                    Text(SettingsPhoneAccounts.serviceState(a, session).words).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                    Text(a.provider).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                }
                .accessibilityElement(children: .combine).whooshAx("iphone-settings.account.servers")
                Spacer(minLength: WhooshSpacing.s8)
                if failing {
                    Button { _ = SettingsPhoneAccountActs.signIn(m) } label: {
                        Text(SettingsPhoneWords.signInAgain).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.accent).frame(minHeight: PhoneMetrics.roundButton)
                    }
                    .buttonStyle(PressStyle()).whooshAx("iphone-settings.account.sign-in")
                }
            }
            .phoneGroupRow()
        }
        SettingsPhoneSection(title: SettingsPhoneWords.sync)
        SettingsPhoneCard {
            SettingsPhoneSwitchRow(ax: "iphone-settings.account.pause", title: SettingsPhoneWords.pause, sub: SettingsPhoneWords.pauseLine, on: a.paused) { _ = SettingsPhoneAccountActs.pause() }
            SettingsPhoneDivider()
            SettingsPhoneSwitchRow(ax: "iphone-settings.account.notifications", title: SettingsPhoneWords.banners, sub: SettingsPhoneWords.bannersLine, on: !session.isMuted(a.id)) { _ = SettingsPhoneAccountActs.banners() }
        }
        if let why = session.failure { SettingsPhoneNote(text: why).accessibilityIdentifier("iphone-settings.account.error") }
        SettingsPhoneCard {
            SettingsPhoneLine(ax: "iphone-settings.account.remove", title: SettingsPhoneWords.removeFromPhone, tone: .destructive) { _ = SettingsPhoneAccountActs.askRemove() }
        }
    }
}

extension SettingsPhoneAccountPage {
    /// The colour choice: a dot per colour, the account's own ringed; a tap saves it with the core's `setAccountColour`.
    func colours(_ a: AccountEntry) -> some View {
        let palette: [String] = SettingsPhoneAccounts.palette(session, own: a.colour)
        return HStack(spacing: SettingsPhoneMetrics.colourGap) {
            ForEach(palette, id: \.self) { hex in
                SettingsPhoneColourDot(hex: hex, chosen: hex == a.colour)
            }
        }
    }
}

/// One colour dot (the account's colour from `AccountColour.ring`), ringed when it is the account's own.
struct SettingsPhoneColourDot: View {
    let hex: String
    let chosen: Bool

    var body: some View {
        let side: CGFloat = SettingsPhoneMetrics.colourDot
        let ring: CGFloat = chosen ? SettingsPhoneMetrics.chosenRing : 0
        let gap: CGFloat = chosen ? SettingsPhoneMetrics.dotCardGap : 0
        let id: String = "iphone-settings.account.colour." + SettingsPhoneAccounts.hexId(hex)
        Button { _ = SettingsPhoneAccountActs.pickColour(hex) } label: {
            // the board's `.cdots i{20px}` and `i.on{box-shadow: 0 0 0 2px card, 0 0 0 4px accent}`: the rings are drawn outside the dot and take no room
            Circle().fill(AccountColour.ring(hex)).frame(width: side, height: side)
                .overlay(Circle().strokeBorder(PhoneGround.card, lineWidth: gap).padding(-gap))
                .overlay(Circle().strokeBorder(WhooshPalette.accent, lineWidth: ring).padding(-(gap + ring)))
                .contentShape(Circle())
        }
        .buttonStyle(PressStyle())
        .accessibilityLabel(hex)
        .whooshAx(id)
    }
}

/// The review before a removal: which account, what goes, Cancel or Remove. An opaque card on a dim ground; nothing of the page shows through the card.
struct SettingsPhoneRemoveReview: View {
    let account: AccountEntry

    var body: some View {
        ZStack {
            PhoneFrameDim(id: "iphone-settings.account.remove.dim") { _ = SettingsPhoneAccountActs.cancelRemove() }   // the frame's one dim, blurred, over the whole screen
            VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
                Text(SettingsPhoneWords.removeTitle).phoneText(PhoneType.title3).foregroundStyle(WhooshPalette.label)
                Text(account.name + " · " + account.address).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                    .accessibilityIdentifier("iphone-settings.account.remove.name")
                Text(SettingsPhoneAccountActs.sentence(account)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                    .fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("iphone-settings.account.remove.line")
                HStack(spacing: WhooshSpacing.s12) {
                    Button { _ = SettingsPhoneAccountActs.cancelRemove() } label: {
                        Text(SettingsPhoneWords.cancel).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                            .frame(maxWidth: .infinity, minHeight: SettingsPhoneMetrics.retryHeight).background(Capsule().fill(WhooshPalette.fill))
                    }
                    .buttonStyle(PressStyle()).whooshAx("iphone-settings.account.remove.cancel")
                    Button { _ = SettingsPhoneAccountActs.confirmRemove() } label: {
                        Text(SettingsPhoneWords.removeAccount).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.onAccent)
                            .frame(maxWidth: .infinity, minHeight: SettingsPhoneMetrics.retryHeight).background(Capsule().fill(SettingsHue.red))
                    }
                    .buttonStyle(PressStyle()).whooshAx("iphone-settings.account.remove.confirm")
                }
            }
            .padding(PhoneMetrics.gutter + WhooshSpacing.s4)
            .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
            .padding(.horizontal, PhoneMetrics.gutter)
            .accessibilityElement(children: .contain).whooshAx("iphone-settings.account.remove.review")
        }
        .transition(.opacity)
    }
}

/// The account's signature (the core's `setSignature`, the text the Mac's Signature field saves): a field showing the saved text or what is typed,
/// and Save while the typed text differs. The draft is the Mac session's (`AccountsSession.signatureDrafts`), so the socket's `type` fills it the same way.
struct SettingsPhoneSignature: View {
    let account: AccountEntry
    @State private var session = AccountsSession.shared
    @FocusState private var typing: Bool

    private var text: String { session.signatureDrafts[account.id] ?? account.signature }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            TextField(SettingsPhoneWords.signatureNone, text: Binding(get: { text }, set: { session.setSignatureDraft($0, for: account.id) }), axis: .vertical)
                .phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).focused($typing)
                .phoneGroupRow()
                .onChange(of: typing) { _, now in if now { _ = SettingsPhoneAccountActs.focusSignature() } }
                .whooshAx("iphone-settings.account.signature")
            if text != account.signature {
                SettingsPhoneDivider()
                SettingsPhoneLine(ax: "iphone-settings.account.signature.save", title: SettingsPhoneWords.save, tone: .link) { _ = SettingsPhoneAccountActs.saveSignature() }
            }
        }
    }
}
