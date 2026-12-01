import SwiftUI

/// Screen 50: one person. Their circle and name, every address that is theirs as one card, the offer to merge a look-alike into it, and all their mail
/// newest first with each row's account. The way back and the field (search this sender's mail) are the frame's keys (PeoplePhoneKeys).
/// The page reads the person from the core every time it is drawn, so a merge shows at once: one card, both addresses, every mail of both.
struct PersonPagePhone: View {
    let address: String
    private let m = AppModel.shared
    private let state = PeoplePhoneState.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let _ = state.revision
        let _ = m.mailRevision
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            if let c = PhoneContactReader.read(address: address, m) {
                page(c)
            } else {
                PhoneEmpty(symbol: "person.crop.circle", title: PeoplePhoneWords.pickPerson, line: "")
            }
        }
        .safeAreaInset(edge: .top, spacing: 0) { PhoneTopLine(surface: PeopleIds.people).phoneTopBand(ground: PhoneGround.grouped, scroll: PeopleIds.people + ".person." + address) }   // E1.3
        .phoneBarHidden()
        .accessibilityIdentifier("iphone-people.contact")
    }

    private func page(_ c: PhoneContactRead) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
                head(c)
                actions(c)
                if let other = c.lookAlike { mergeOffer(c, other).transition(.opacity) }
                // the drawing shows one address under the name; a merged person holds several, each its own line (the Mac's card)
                if c.addresses.count > 1 {
                    PeopleEyebrow(title: PeoplePhoneWords.addresses, count: c.addresses.count)
                    PhoneGroupCard {
                        ForEach(Array(c.addresses.enumerated()), id: \.element) { i, a in
                            if i > 0 { PhoneHair() }
                            Text(a).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                                .padding(.horizontal, PhoneMetrics.gutter).frame(maxWidth: .infinity, minHeight: PhoneMetrics.mailboxRow, alignment: .leading)
                                .accessibilityIdentifier("iphone-people.contact.address.\(i)")
                        }
                    }
                }
                PeopleEyebrow(title: PeoplePhoneWords.mailWith(c.name), count: c.messages.count)
                PhoneGroupCard {
                    if c.messages.isEmpty {
                        Text(PeoplePhoneWords.noMail).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                            .padding(PhoneMetrics.gutter).frame(maxWidth: .infinity, alignment: .leading)
                    }
                    ForEach(Array(c.messages.enumerated()), id: \.element.messageId) { i, r in
                        Button { guard PhoneLinePress.allowed() else { return }; _ = PhoneMailDoor.open(r.messageId, in: m) } label: { PhoneRow(row: r, account: PhoneAccounts.of(r.accountId, in: m)) }
                            .buttonStyle(PhoneRowPress())
                            .whooshAx(PeopleIds.contactMail(i))
                    }
                }
            }
            .padding(.bottom, PhoneMetrics.listBottomRoom)
        }
        .scrollIndicators(.hidden)
        .phoneTopBandScroll(PeopleIds.people + ".person." + address)   // E2.9: the band's edge follows this list's top (PhoneTopScrollWriter)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: c.addresses)
    }

    /// VIP and Block (board screen 50). Block never acts on one tap: it opens a confirm that names the address, with Cancel.
    private func actions(_ c: PhoneContactRead) -> some View {
        let vip = PeopleReader.isVip(c, m)
        let address = c.addresses.first ?? ""
        let blocked = PeopleReader.isBlocked(address, m)
        let owner = PeopleReader.isOwner(c, m)
        let blocker = PeopleReader.vipBlocker(c, m)
        return VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            PhoneGroupCard {
                if !owner, let blocker {
                    HStack(spacing: WhooshSpacing.s12) {
                        PeopleActionTile(symbol: "star")
                        Text(PeoplePhoneWords.signInForVip(blocker.name)).foregroundStyle(WhooshPalette.secondaryLabel)
                        Spacer()
                    }
                    .phoneText(PhoneType.body).padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PeoplePhoneMetrics.actionRow)
                    .accessibilityElement(children: .combine).accessibilityIdentifier(PeopleIds.vip + ".state")
                    PhoneHair()
                } else if !owner {
                    Toggle(isOn: Binding(get: { vip }, set: { _ in _ = state.toggleVip(c, m) })) {
                        HStack(spacing: WhooshSpacing.s12) {
                            PeopleActionTile(symbol: vip ? "star.fill" : "star")
                            Text(PeoplePhoneWords.vip).foregroundStyle(WhooshPalette.label)
                        }
                    }
                    .tint(WhooshPalette.accent).onChange(of: vip) { PhoneTouchRecord.acted() }
                    .phoneText(PhoneType.body).padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PeoplePhoneMetrics.actionRow)
                    .whooshAx(PeopleIds.vip)
                    PhoneHair()
                }
                if blocked {
                    HStack(spacing: WhooshSpacing.s12) {
                        Image(systemName: "nosign").foregroundStyle(WhooshPalette.secondaryLabel).frame(width: WhooshSpacing.s24)
                        Text(PeoplePhoneWords.blocked).foregroundStyle(WhooshPalette.secondaryLabel)
                        Spacer()
                    }
                    .phoneText(PhoneType.body).padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PeoplePhoneMetrics.actionRow)
                    .accessibilityElement(children: .combine).accessibilityIdentifier(PeopleIds.block + ".state")
                } else {
                    Button { guard PhoneLinePress.allowed() else { return }; _ = state.askBlock(address) } label: {
                        HStack(spacing: WhooshSpacing.s12) {
                            PeopleActionTile(symbol: "nosign")
                            Text(PeoplePhoneWords.block).foregroundStyle(WhooshSystemHue.red)
                            Spacer()
                        }
                        .phoneText(PhoneType.body).padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PeoplePhoneMetrics.actionRow).contentShape(Rectangle())
                    }
                    .buttonStyle(PhoneRowPress()).whooshAx(PeopleIds.block)
                }
            }
            if let ask = state.confirmBlock { blockConfirm(ask).transition(.opacity) }
            if let why = state.actFailure { PhoneNote(words: why, tint: AnyShapeStyle(WhooshPalette.warning)) }
        }
    }

    private func blockConfirm(_ address: String) -> some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            Text(PeoplePhoneWords.blockAsk(address.replacingOccurrences(of: "@", with: "\u{200B}@"))).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.label)
            // What the engine does, in the open mail's own words: one act, one text.
            Text(ThreadPhoneWords.blockLine).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
            HStack(spacing: WhooshSpacing.s8) {
                Button { _ = state.confirmBlockNow(m) } label: {
                    Text(PeoplePhoneWords.block).phoneText(PhoneType.headline).foregroundStyle(WhooshSystemHue.danger)
                        .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.roundButton).whooshGlass(in: Capsule())
                }
                .buttonStyle(PressStyle()).whooshAx(PeopleIds.blockConfirm)
                Button { _ = state.cancelBlock() } label: {
                    Text(PeoplePhoneWords.cancel).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
                        .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.roundButton).whooshGlass(in: Capsule())
                }
                .buttonStyle(PressStyle()).whooshAx(PeopleIds.blockCancel)
            }
        }
        .padding(PhoneMetrics.gutter).frame(maxWidth: .infinity, alignment: .leading)
        .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter)
    }

    private func head(_ c: PhoneContactRead) -> some View {
        VStack(spacing: PeoplePhoneMetrics.headGapName) {
            PeopleHeadMark(name: c.name).padding(.bottom, PeoplePhoneMetrics.headGapMark)
            Text(c.name).phoneText(PeoplePhoneDrawn.headName).foregroundStyle(WhooshPalette.label).lineLimit(2).multilineTextAlignment(.center)
                .accessibilityAddTraits(.isHeader).accessibilityIdentifier("iphone-people.contact.name")
            Text(c.addresses.first ?? "").phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel).lineLimit(1)
        }
        .frame(maxWidth: .infinity).padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PeoplePhoneMetrics.headGapCard)
    }

    /// The look-alike (the same name, or an address at one of this person's domains): one sentence, one button. A refusal stays in place in the core's
    /// words, and the button stays, so the next act is the same tap.
    private func mergeOffer(_ c: PhoneContactRead, _ other: PhoneLookAlike) -> some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            (Text(PeoplePhoneWords.sameSender(other.address)).foregroundStyle(WhooshPalette.secondaryLabel))
                .phoneText(PhoneType.footnote)
            if let why = state.mergeFailure {
                Text(why).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.warning).fixedSize(horizontal: false, vertical: true)
            }
            Button { _ = state.merge(c, m) } label: {
                Text(PeoplePhoneWords.mergeInto).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.accent)
                    .frame(minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).whooshAx(PeopleIds.merge)
        }
        // `.stline{border:1.5px dashed rgba(120,120,128,.35);border-radius:12px}` (index.html:237): a dashed note, not a card
        .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s8).frame(maxWidth: .infinity, alignment: .leading)
        .overlay(RoundedRectangle(cornerRadius: PeoplePhoneMetrics.actionTileRadius * 1.5, style: .continuous)
            .strokeBorder(WhooshPalette.separator, style: StrokeStyle(lineWidth: WhooshMetrics.separator * 1.5, dash: [WhooshSpacing.s4 * 1.5, WhooshSpacing.s4])))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s4)
    }
}
