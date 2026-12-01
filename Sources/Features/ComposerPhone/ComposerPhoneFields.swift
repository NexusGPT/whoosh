import SwiftUI

#if os(iOS)
private extension View {
    func addressField() -> some View { textInputAutocapitalization(.never).keyboardType(.emailAddress).autocorrectionDisabled() }
}
#else
private extension View { func addressField() -> some View { self } }
#endif

/// One row of the header grid (`.cf`, kit.css:60): a label column of 62, the content, a hairline under it; 46 high at least (above Apple's 44 target).
struct ComposerPhoneRow<Content: View>: View {
    let label: String
    @ViewBuilder var content: Content

    var body: some View {
        VStack(spacing: 0) {
            HStack(alignment: .center, spacing: PhoneMetrics.composerRowGap) {
                Text(label).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel)      // `.cf b` weight 400, in the frame's second ink (no faded word)
                    .frame(width: PhoneMetrics.composerLabelColumn, alignment: .leading)
                content
            }
            .padding(.horizontal, PhoneMetrics.gutter)
            .frame(minHeight: PhoneMetrics.composerRowMin - WhooshMetrics.separator)      // 46 with the hairline inside (the drawn row's box)
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator)
        }
    }
}

/// To, Cc and Bcc: chips for the addresses already in, then the field. Return, a comma or leaving the field turns the typed address into a chip.
struct ComposerPhoneRecipients: View {
    enum Kind { case to, cc, bcc
        var field: ComposerPhoneState.Field { switch self { case .to: .to; case .cc: .cc; case .bcc: .bcc } }
        var key: String { field.rawValue }
        var label: String { switch self { case .to: ComposerWords.to; case .cc: ComposerWords.cc; case .bcc: ComposerWords.bcc } }
    }
    let kind: Kind
    @Bindable var model: ComposerModel
    var focus: FocusState<ComposerPhoneState.Field?>.Binding

    private var addresses: [String] { switch kind { case .to: model.to; case .cc: model.cc; case .bcc: model.bcc } }
    private var input: Binding<String> {
        switch kind { case .to: $model.toInput; case .cc: $model.ccInput; case .bcc: $model.bccInput }
    }
    private var recipientField: ComposerModel.RecipientField { switch kind { case .to: .to; case .cc: .cc; case .bcc: .bcc } }

    var body: some View {
        ComposerPhoneRow(label: kind.label) {
            HStack(spacing: WhooshSpacing.s6) {
                ForEach(Array(addresses.enumerated()), id: \.element) { i, a in chip(a, index: i) }
                TextField("", text: input)
                    .focused(focus, equals: kind.field)
                    .addressField()
                    .phoneText(PhoneType.callout)
                    .submitLabel(.next)
                    .onSubmit { _ = model.commitRecipient(recipientField) }
                    .onChange(of: input.wrappedValue) { _, v in
                        if let c = v.last, c == "," || c == ";" { _ = model.commitRecipient(recipientField) }
                    }
                    .accessibilityLabel(kind.label)
                    .accessibilityIdentifier(kind == .to ? ComposerPhoneIds.to : kind == .cc ? ComposerPhoneIds.cc : ComposerPhoneIds.bcc)
                    .frame(minWidth: PhoneMetrics.roundButton * 2)
            }
        }
    }

    private func chip(_ address: String, index i: Int) -> some View {
        HStack(spacing: WhooshSpacing.s4) {
            Text(model.contactName(address) ?? address).phoneText(PhoneType.chip).foregroundStyle(WhooshPalette.accent).lineLimit(1)   // `.cto`: the name (the Mac's chip), else the address; the accent
            Button { model.removeRecipient(address) } label: {
                Image(systemName: "xmark").font(.system(size: PhoneMetrics.composerChipCrossFont, weight: .medium)).foregroundStyle(WhooshPalette.accent)
                    .contentShape(Rectangle().inset(by: -WhooshSpacing.s16))
            }
            .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Remove %@", address))
            .accessibilityIdentifier(ComposerPhoneIds.chipRemove(kind.key, i))
        }
        .padding(.leading, PhoneMetrics.composerChipLead).padding(.trailing, PhoneMetrics.composerChipTrail).padding(.vertical, PhoneMetrics.composerChipVertical)
        .background(WhooshPalette.mine, in: RoundedRectangle(cornerRadius: PhoneMetrics.composerChipRadius, style: .continuous))
    }
}

/// The From row: the account that sends, with its real mark; a tap opens the list of accounts (a sheet, `ComposerPhoneFromList`).
struct ComposerPhoneFrom: View {
    let state: ComposerPhoneState
    private let m = AppModel.shared

    var body: some View {
        let a = state.current(m)
        ComposerPhoneRow(label: ComposerWords.from) {
            Button { PhoneTouchRecord.acted(); state.fromOpen = true } label: {
                HStack(spacing: WhooshSpacing.s8) {
                    if let a { PhoneAccountMark(account: a) }
                    Text(a?.address ?? "").phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    Spacer(minLength: 0)
                    Image(systemName: "chevron.up.chevron.down").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                        .foregroundStyle(WhooshPalette.tertiaryLabel)
                }
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(ComposerWords.from)
            .accessibilityValue(a?.address ?? "")
            .accessibilityIdentifier(ComposerPhoneIds.from)
        }
    }
}

/// The accounts a message can go out from: each with its mark and address; the one that sends carries a check.
struct ComposerPhoneFromList: View {
    let state: ComposerPhoneState
    private let m = AppModel.shared

    var body: some View {
        VStack(spacing: 0) {
            Text(Words.text("From")).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                .frame(maxWidth: .infinity).frame(minHeight: PhoneMetrics.groupRowMin).accessibilityAddTraits(.isHeader)      // the board's list sheet title row: `.gr` min-height 46 (the old `groupRow` 52 is gone)
            ScrollView {
                VStack(spacing: 0) {
                    ForEach(Array(state.accountChoices(m).enumerated()), id: \.element.id) { i, a in
                        Button { guard PhoneLinePress.allowed() else { return }; PhoneTouchRecord.acted(); state.pickFrom(i, m) } label: {
                            HStack(spacing: WhooshSpacing.s12) {
                                PhoneAccountMark(account: a)
                                VStack(alignment: .leading, spacing: 0) {
                                    Text(a.name).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                                    Text(a.needsAttention ? "Sign in again" : a.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                                }
                                Spacer(minLength: 0)
                                if a.id == state.model.fromId { Image(systemName: "checkmark").foregroundStyle(WhooshPalette.accent) }
                            }
                            .padding(.horizontal, PhoneMetrics.gutter).frame(height: PhoneMetrics.accountRow).contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier(ComposerPhoneIds.fromChoice(i))
                    }
                }
            }
        }
        .background(Color.clear)
    }
}

/// Screen 41: the people the typed letters match (the person being answered, a contact the core has, mail received and sent), under To.
/// Each row is a round with the person's initials, the name and the address; one tap makes the chip and clears the letters.
struct ComposerPhoneCompletions: View {
    @Bindable var model: ComposerModel

    var body: some View {
        let found = Array(model.completions.prefix(3))
        if !found.isEmpty {
            VStack(spacing: 0) {
                ForEach(Array(found.enumerated()), id: \.element.id) { i, s in
                    Button { guard PhoneLinePress.allowed() else { return }; PhoneTouchRecord.acted(); model.to.append(s.address); model.toInput = "" } label: {
                        HStack(spacing: WhooshSpacing.s12) {
                            PhonePersonMark(name: s.name)
                            VStack(alignment: .leading, spacing: 0) {
                                Text(s.name).phoneText(PhoneType.personName).foregroundStyle(WhooshPalette.label).lineLimit(1)      // `.pp b`: 16, weight 500
                                Text(s.address).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                            }
                            Spacer(minLength: 0)
                            if let a = Self.account(of: s.address) { PhoneAccountMark(account: a) }     // the drawing (frame 41): the account the person writes to, at the row's end
                        }
                        .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, PhoneMetrics.composerSuggestionVertical).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.completion(i))
                    Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator)
                }
            }
            .background(PhoneGround.list)
        }
    }

    /// The account the latest mail with this address came to (the inbox's rows know it), as the phone's account mark draws it; nil when no mail of the list has it.
    static func account(of address: String) -> PhoneAccount? {
        let m = AppModel.shared
        guard let id = m.rows.first(where: { $0.senderAddress.lowercased() == address.lowercased() })?.accountId else { return nil }
        return ComposerPhoneState.shared.accountChoices(m).first { $0.id == id }
    }
}
