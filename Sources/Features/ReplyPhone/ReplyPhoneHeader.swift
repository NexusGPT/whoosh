import SwiftUI

#if os(iOS)
private extension View {
    func replyAddressField() -> some View { textInputAutocapitalization(.never).keyboardType(.emailAddress).autocorrectionDisabled() }
}
#else
private extension View { func replyAddressField() -> some View { self } }
#endif

/// One row of the reply's header: its label, the content, a hairline under it, 44 pt high at least (Apple's target). Screens 33 and 34.
struct ReplyPhoneRow<Content: View>: View {
    /// The label column: one width for every row, so the To chip, the From address, Cc and Subject start on one line (kit.css:60 `.cf b`, 62).
    static var labelWidth: CGFloat { WhooshSpacing.s32 * 2 - WhooshSpacing.s2 }
    let label: String
    @ViewBuilder var content: Content

    var body: some View {
        VStack(spacing: 0) {
            HStack(alignment: .center, spacing: WhooshSpacing.s10) {
                Text(label).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel).frame(width: Self.labelWidth, alignment: .leading)
                content
            }
            .padding(.horizontal, PhoneMetrics.gutter)
            .frame(minHeight: PhoneMetrics.roundButton + WhooshSpacing.s2 - WhooshMetrics.separator)   // `.cf` min-height 46 INCLUDING its 1 pt line: the lines are 46 apart
            Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator).padding(.leading, PhoneMetrics.gutter)
        }
    }
}

/// The reply's header: closed it is the To row with "Cc, From" at its end (screen 33); opened it is From, To, Cc and Subject (screen 34).
/// The state is the Mac quick reply's header (QuickReplyHeaderState), so an edited header sends through a draft exactly as on the Mac.
struct ReplyPhoneHeader: View {
    @Bindable var q: QuickReplyModel
    @Bindable var header: QuickReplyHeaderState
    var focus: FocusState<ReplyPhoneFocus?>.Binding
    /// The id the reply is asked to open on ("" = the open mail): the first frame's chip is drawn only when it is the mail whose sender is read.
    var argument = ""
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(spacing: 0) {
            if header.open { fromRow }
            toRow
            if header.open {
                ReplyPhoneRow(label: ReplyPhoneWords.cc) {
                    TextField("", text: $header.cc).focused(focus, equals: .cc).replyAddressField().phoneText(PhoneType.callout)
                        .accessibilityLabel(ReplyPhoneWords.cc).whooshAx(ReplyPhoneIds.cc)
                }
                ReplyPhoneRow(label: ReplyPhoneWords.subject) {
                    TextField("", text: $header.subject).focused(focus, equals: .subject).phoneText(PhoneType.callout)
                        .accessibilityLabel(ReplyPhoneWords.subject).whooshAx(ReplyPhoneIds.subject)
                }
                if let words = header.refusal {
                    Text(words).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s8)
                        .whooshAx(ReplyPhoneIds.line)
                }
            }
        }
        .animation(reduceMotion ? nil : WhooshMotion.unfold, value: header.open)
        .whooshAx(ReplyPhoneIds.header)
    }

    /// Before `begin` has opened the reply: the sender of the open mail, read from the rows the app already holds (`knownRow` reads memory only, no core read).
    private var firstTo: String? {
        let m = AppModel.shared
        guard !q.isOpen, let id = ThreadPhoneState.shared.target(m), argument.isEmpty || argument == id, let name = m.knownRow(id)?.senderName, !name.isEmpty else { return nil }
        return name
    }

    private var toRow: some View {
        ReplyPhoneRow(label: ReplyPhoneWords.to) {
            HStack(spacing: WhooshSpacing.s6) {
                ForEach(Array(header.to.enumerated()), id: \.element.id) { i, r in chip(r, index: i) }
                if header.to.isEmpty, let first = firstTo { ReplyPhoneChip(name: first, cross: false) }      // the first frame: the sender of the mail on screen, from memory; the full line follows with `begin`
                Spacer(minLength: 0)
                Button { PhoneTouchRecord.acted(); header.toggle() } label: {
                    HStack(spacing: WhooshSpacing.s2) {
                        Text(ReplyPhoneWords.moreFields).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)   // `.cf small`: the small size
                        Image(systemName: "chevron.down").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                            .foregroundStyle(WhooshPalette.tertiaryLabel).rotationEffect(.degrees(header.open ? 180 : 0))
                    }
                    .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityValue(header.open ? "open" : "").whooshAx(ReplyPhoneIds.headerToggle)
            }
            .whooshAx(ReplyPhoneIds.to)
        }
    }

    /// The sender: its mark and address; a tap opens the list of accounts under it (a pick changes the sender on the same frame).
    private var fromRow: some View {
        VStack(spacing: 0) {
            ReplyPhoneRow(label: ReplyPhoneWords.from) {
                Button { PhoneTouchRecord.acted(); _ = q.toggleFrom() } label: {
                    HStack(spacing: WhooshSpacing.s8) {
                        if let a = sender { PhoneAccountMark(account: a) }
                        Text(q.context.from).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.label).lineLimit(1)
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.down").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                            .foregroundStyle(WhooshPalette.tertiaryLabel)
                    }
                    .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityLabel(ReplyPhoneWords.from).accessibilityValue(q.context.from).whooshAx(ReplyPhoneIds.from)
            }
            if q.fromOpen {
                ForEach(Array(q.accounts.enumerated()), id: \.element.id) { i, a in
                    Button { guard PhoneLinePress.allowed() else { return }; PhoneTouchRecord.acted(); _ = q.pickAccount(a.id) } label: {
                        HStack(spacing: WhooshSpacing.s12) {
                            Text(a.address).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).lineLimit(1)
                            Spacer(minLength: 0)
                            if a.id == q.context.accountId { Image(systemName: "checkmark").foregroundStyle(WhooshPalette.accent) }
                        }
                        .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).whooshAx(ReplyPhoneIds.fromChoice(i))
                }
            }
        }
    }

    private var sender: PhoneAccount? {
        guard let a = q.accounts.first(where: { $0.id == q.context.accountId }) else { return nil }
        return PhoneAccount(id: a.id, name: a.name, address: a.address, colour: a.colour, group: nil, iconId: a.iconId, needsAttention: false)
    }

    private func chip(_ r: ReplyRecipient, index i: Int) -> some View {
        HStack(spacing: WhooshSpacing.s2) {
            Text(r.name.isEmpty ? r.address : r.name).phoneText(PhoneType.replyChip).foregroundStyle(WhooshPalette.selection).lineLimit(1)
            Button { _ = header.remove(at: i) } label: {
                Image(systemName: "xmark").font(.system(size: PhoneType.footnote.size - WhooshSpacing.s4, weight: .bold)).foregroundStyle(WhooshPalette.selection)
                    .frame(width: WhooshSpacing.s20, height: WhooshSpacing.s20).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Remove %@", r.name.isEmpty ? r.address : r.name)).whooshAx(ReplyPhoneIds.toRemove(i))
        }
        .padding(.leading, WhooshSpacing.s10).padding(.trailing, WhooshSpacing.s4).padding(.vertical, WhooshSpacing.s2)   // drawing `.cto`: 14 pt words, a small chip
        .background(Capsule().fill(WhooshPalette.selection.opacity(0.14)))   // drawing 33/34: the recipient chip is blue
        .whooshAx(ReplyPhoneIds.toChip(i))
    }
}

/// The recipient chip as the dictation screen shows it (drawing 36, `.cto`): the name on the tint, its cross; nothing to press while the microphone works.
struct ReplyPhoneChip: View {
    let name: String
    /// The cross is drawn only where it can be pressed (the first frame's chip, before the reply is open, carries none).
    var cross = true

    var body: some View {
        HStack(spacing: WhooshSpacing.s2) {
            Text(name).phoneText(PhoneType.replyChip).foregroundStyle(WhooshPalette.selection).lineLimit(1)
            if cross { Image(systemName: "xmark").font(.system(size: PhoneType.footnote.size - WhooshSpacing.s4, weight: .bold)).foregroundStyle(WhooshPalette.selection)   // `.cto svg` 11 pt
                .frame(width: WhooshSpacing.s20, height: WhooshSpacing.s20).accessibilityHidden(true) }
        }
        .padding(.leading, WhooshSpacing.s10).padding(.trailing, cross ? WhooshSpacing.s4 : WhooshSpacing.s10).padding(.vertical, WhooshSpacing.s2)
        .background(Capsule().fill(WhooshPalette.selection.opacity(0.14)))
    }
}

/// The field that can hold the keyboard on the reply screen.
enum ReplyPhoneFocus: Hashable { case body, cc, subject, instruction, change }
