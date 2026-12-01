import SwiftUI

/// One chain of a card (screen 46): its head with how its rules combine, its rule lines, Add a rule, and the eight facts of the mail under a
/// disclosure. The Entry card holds one or more chains (a mail that fits any one is picked); the Exit card holds one. The chain's key is the Mac
/// socket's: `entry`, `other1`.., `exit`. Every edit is the Mac model's (`editChain`, `addRule`, `removeRule`, `setFact`, `setMode`).
struct LabelChainPhone: View {
    let key: String
    let ref: ChainRef
    let lead: String
    var removable = false
    private let state = LabelsContactsPhoneState.shared
    private var model: LabelInspectorModel { state.editor }
    private var ax: String { "iphone-labels-contacts.chain.\(key)" }

    var body: some View {
        let chain = model.chain(ref) ?? ChainDraft(rows: [])
        PhoneStepCard {
            VStack(alignment: .leading, spacing: 0) {
                head(chain).padding(.bottom, LabelsPhoneMetrics.headToRules).background(Color.clear.whooshAx("\(ax).head.box"))
                VStack(alignment: .leading, spacing: 0) {      // the rule rows touch: `.rl` pads 5 and 5 and nothing more
                    ForEach(Array(chain.rows.enumerated()), id: \.element.id) { i, r in
                        LabelRuleLinePhone(ref: ref, key: key, index: i, rule: r)
                    }
                }
                addRule
                facts(chain)
            }
            .padding(.horizontal, LabelsPhoneMetrics.chainPadH).padding(.vertical, WhooshSpacing.s8)
        }
    }

    // MARK: the head

    private func head(_ chain: ChainDraft) -> some View {
        HStack(spacing: WhooshSpacing.s6) {
            // the drawing's one caption, "CHAIN 1 · ALL MUST HOLD" (`.chn > small`); how the rules combine is its second half, a menu in the same capitals
            Text(lead).textCase(.uppercase)
            Text("·")
            Menu {
                Button(Words.text("All of these")) { PhoneTouchRecord.acted(); model.setMode(ref, .all) }.accessibilityIdentifier("\(ax).match.all")
                Button(Words.text("Any of these")) { PhoneTouchRecord.acted(); model.setMode(ref, .any) }.accessibilityIdentifier("\(ax).match.any")
            } label: {
                Text(Words.text(chain.matchMode == .all ? "All of these" : "Any of these")).textCase(.uppercase).foregroundStyle(WhooshPalette.accent)
            }
            .accessibilityIdentifier("\(ax).match")
            Spacer(minLength: WhooshSpacing.s8)
            if removable {
                Button {
                    if case .other(let cid) = ref { model.removeChain(cid) }
                } label: {
                    Image(systemName: "xmark.circle.fill").font(.system(size: PhoneType.title3.size)).foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityLabel(LabelsPhoneWords.removeChain).accessibilityIdentifier("\(ax).remove")
            }
        }
        .phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
    }

    private var addRule: some View {
        Button { state.addRuleAndOpen(key, ref) } label: {
            HStack(spacing: WhooshSpacing.s6) {
                Image(systemName: "plus")
                Text(LabelsPhoneWords.addRule)
            }
            .phoneText(LabelsPhoneType.add).foregroundStyle(WhooshPalette.accent)
            .padding(.top, LabelsPhoneMetrics.addPadTop).padding(.bottom, LabelsPhoneMetrics.addPadBottom)
            .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())      // `.addr{font-size:15px;padding:8px 0 10px}`
        }
        .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).rule.add").background(Color.clear.whooshAx("\(ax).rule.add.box"))
    }

    // MARK: the facts

    /// The two facts the drawing shows open (frame 46: Read, Replied), each with Any / Yes / No; the other facts stay under "About the mail".
    static func drawn(_ f: MessageFact) -> Bool { f == .unread || f == .repliedByMe }

    @ViewBuilder private func facts(_ chain: ChainDraft) -> some View {
        let open = state.factsOpen.contains(key)
        ForEach(Array(ChainDraft.order.enumerated()), id: \.offset) { i, fact in
            if Self.drawn(fact) { factRow(i, fact, chain) }
        }
        Button {
            if open { state.factsOpen.remove(key) } else { state.factsOpen.insert(key) }
        } label: {
            HStack(spacing: WhooshSpacing.s6) {
                Text(LabelsPhoneWords.aboutTheMail)
                Text(LabelsPhoneWords.factsSet(chain.setFacts)).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                Spacer(minLength: 0)
                Image(systemName: open ? "chevron.up" : "chevron.down").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                    .foregroundStyle(WhooshPalette.tertiaryLabel)
            }
            .phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
            .frame(maxWidth: .infinity, minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).facts")
        if open {
            ForEach(Array(ChainDraft.order.enumerated()), id: \.offset) { i, fact in
                if !Self.drawn(fact) { factRow(i, fact, chain) }
            }
        }
    }

    /// One fact: its title at the left, the three-way switch at the right (the drawing's `.gr` with a `.seg`).
    private func factRow(_ i: Int, _ fact: MessageFact, _ chain: ChainDraft) -> some View {
        HStack(spacing: WhooshSpacing.s6) {
            Text(FlowFacts.title(fact)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).lineLimit(1)
            Spacer(minLength: WhooshSpacing.s8)
            HStack(spacing: 0) {
                choice(i, fact, .any, LabelsPhoneWords.anyOne, "any", chain.facts[i])
                choice(i, fact, .yes, LabelsPhoneWords.yes, "yes", chain.facts[i])
                choice(i, fact, .no, LabelsPhoneWords.no, "no", chain.facts[i])
            }
            .padding(WhooshSpacing.s2).background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: LabelsPhoneMetrics.chipRadius, style: .continuous))
        }
        .frame(minHeight: PhoneMetrics.roundButton)
    }

    private func choice(_ i: Int, _ fact: MessageFact, _ s: FactState, _ word: String, _ id: String, _ now: FactState) -> some View {
        Button { model.setFact(ref, i, s) } label: {
            Text(word).phoneText(PhoneType.footnote, emphasized: now == s).foregroundStyle(WhooshPalette.label).padding(.horizontal, WhooshSpacing.s10)
                .frame(minHeight: PhoneMetrics.segmentHeight)
                .background(now == s ? AnyShapeStyle(WhooshPalette.thumb) : AnyShapeStyle(Color.clear), in: RoundedRectangle(cornerRadius: LabelsPhoneMetrics.chipRadius, style: .continuous)).phoneHitLeast(.vertical, drawn: PhoneMetrics.segmentHeight)
        }
            .buttonStyle(PressStyle()).accessibilityIdentifier("\(ax).fact.\(messageFactKey(fact: fact)).\(id)")
    }
}
