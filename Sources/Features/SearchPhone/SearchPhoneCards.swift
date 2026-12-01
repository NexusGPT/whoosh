import SwiftUI

/// A filter picker: a glass card over the chips, 44 pt lines, the picked one ticked. A pick narrows the rows on the same frame and
/// puts the card away. Accounts carry their small tile; senders are the people in the rows now; dates are the twelve months.
struct SearchPhoneMenuCard: View {
    let model: SearchPhoneModel
    let menu: SearchPhoneMenu

    var body: some View {
        let options = SearchPhoneRows.menuOptions(menu)
        ScrollView {
            LazyVStack(spacing: 0) {
                ForEach(options, id: \.id) { o in line(o) }
            }
        }
        .scrollIndicators(.hidden)
        .frame(maxHeight: SearchPhoneMetrics.pickerMaxHeight)
        .fixedSize(horizontal: false, vertical: options.count <= SearchPhoneMetrics.pickerRows)
        .padding(.vertical, WhooshSpacing.s4)
        .whooshGlass(in: RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.filter.menu")
    }

    private func line(_ o: SearchPhoneOption) -> some View {
        Button { guard PhoneLinePress.allowed() else { return }; pick(o) } label: {
            HStack(spacing: WhooshSpacing.s12) {
                if let id = o.accountId { PhoneAccountMark(account: PhoneAccounts.of(id, in: AppModel.shared)) }
                Text(o.title).phoneText(PhoneType.body, emphasized: o.on).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: 0)
                if o.on { Image(systemName: "checkmark").font(.system(size: PhoneType.headline.size, weight: .semibold)).foregroundStyle(WhooshPalette.selection) }
            }
            .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: PhoneMetrics.mailboxRow).contentShape(Rectangle())
        }
        .buttonStyle(SearchRowPressStyle())
        .accessibilityAddTraits(o.on ? .isSelected : [])
        .accessibilityIdentifier("iphone-search.filter.\(menu.rawValue).\(o.id)")
    }

    private func pick(_ o: SearchPhoneOption) {
        switch menu {
        case .account: _ = model.setAccount(o.id == "all" ? nil : o.id)
        case .sender: _ = model.setSender(Int(o.id) ?? -1)
        case .date: _ = model.setMonth(o.id)
        }
    }
}

/// The meaning model is not on the phone: one amber dot, one plain line, the door (the AI setup's own fix, the Mac's line made 44 pt).
/// While the model downloads the line becomes the AI setup's progress words and the door rests.
struct SearchPhoneMeaningCard: View {
    let model: SearchPhoneModel
    /// The notice's place in the list's scroll (the reveal's target, `SearchPhoneModel.revealNotice`).
    static let scrollId = "iphone-search.meaning"

    var body: some View {
        // ONE line of at most 44 points while the model is missing: the whole short sentence and its key. The sentence is never cut: when it and the key's word do not
        // fit the width, the key is its download sign alone (a round 44 key, the word kept for VoiceOver); decided by the widths (ViewThatFits), never per frame. Another
        // state keeps the AI setup's own words, every line shown.
        Group {
            if model.meaningOneLine {
                ViewThatFits(in: .horizontal) {
                    row(sentence: line, key: wordKey)
                    row(sentence: line, key: signKey)
                }
            } else {
                row(sentence: Text(model.meaningWords).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true), key: wordKey)
            }
        }
        .padding(.leading, PhoneMetrics.gutter).padding(.trailing, WhooshSpacing.s6).padding(.vertical, model.meaningOneLine ? 0 : WhooshSpacing.s4)
        .whooshGlass(in: RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))
        .contentShape(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous))
        .onTapGesture { PhoneTouchRecord.acted(); _ = model.revealNotice() }      // a tap beside the key brings the whole line into view (the key keeps its own tap)
        .padding(.horizontal, PhoneMetrics.gutter)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.meaning")
        .background { Color.clear.whooshAx("iphone-search.meaning.box") }
        .id(Self.scrollId)      // the list's reveal finds the notice by this id (SearchPhoneModel.revealNotice)
    }

    private var line: some View {
        Text(model.meaningShortWords).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label).lineLimit(1).fixedSize(horizontal: true, vertical: false)
            .accessibilityHint(model.meaningWords).accessibilityIdentifier("iphone-search.meaning.text")
    }

    private func row<S: View, K: View>(sentence: S, key: K) -> some View {
        HStack(spacing: WhooshSpacing.s8) {
            Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot)
            sentence
            Spacer(minLength: 0)
            if model.meaning.state != .working { key }
        }
    }

    private var wordKey: some View {
        Button { _ = model.pressDoor() } label: {
            Text(model.meaningButton).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.selection)
                .padding(.horizontal, WhooshSpacing.s8).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-search.meaning.download")
    }

    /// The same key as its sign alone: the download sign in a 44 point target, its catalogue word read by VoiceOver.
    private var signKey: some View {
        Button { _ = model.pressDoor() } label: {
            Image(systemName: "arrow.down.circle").font(.system(size: PhoneMetrics.tileGlyphSmall)).foregroundStyle(WhooshPalette.selection)
                .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).accessibilityLabel(model.meaningButton).accessibilityIdentifier("iphone-search.meaning.download")
    }
}
