import SwiftUI

/// The pieces every page of the iPhone Settings is made of. They reuse the inbox's grounds, type roles, glass and press.

/// The neutral rounded square of look S1 (screen 52: "the Mac's neutral icon tiles"): a pale tile and a grey line sign.
struct PhonePaneIcon: View {
    let symbol: String

    /// The outlined form of a sign: only a trailing ".fill" goes (a name that merely contains it, "circle.lefthalf.filled", is whole).
    static func outlined(_ name: String) -> String { name.hasSuffix(".fill") ? String(name.dropLast(".fill".count)) : name }

    var body: some View {
        RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous)
            .fill(WhooshPalette.fill)
            // ONE line weight: the outlined form of the Mac's sign (a filled bell or reply arrow is its `.fill` twin without the suffix), at the frame's sign style.
            .overlay(PhoneGroupSign(symbol: Self.outlined(symbol)))
            .frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
            .accessibilityHidden(true)
    }
}

/// A row darkens on the input frame and comes back with the finger: feedback with no delay and no completion handler.
struct SettingsRowPress: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(Color.black.opacity(configuration.isPressed ? SettingsPhoneMetrics.pressDim : 0))
            .onChange(of: configuration.isPressed) { was, now in if was && !now { PhoneTouchRecord.acted() } }
    }
}

/// A state line: when it warns, an amber dot (the warning token) stands before the words, and the words keep their ink (frame 53). Never amber words.
struct SettingsPhoneStateLine: View {
    let text: String
    var warn = false
    /// A device that is up: the dot is the green token (the drawing's green dot before "awake · seen 2 min ago · in sync").
    var up = false
    var style: PhoneTypeRole = .subhead

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s6) {
            if up { Circle().fill(SettingsHue.green).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot).accessibilityHidden(true) }
            if warn { Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot).accessibilityHidden(true) }
            Text(text).phoneText(style == .callout ? PhoneType.callout : (style == .subhead ? PhoneType.subhead : PhoneType.footnote)).foregroundStyle(WhooshPalette.secondaryLabel)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

enum PhoneTypeRole { case subhead, footnote, callout }

/// A group's name above its card, in the Mailboxes screen's section voice.
struct SettingsPhoneSection: View {
    let title: String
    var body: some View {
        // Small capitals in the third ink, as the drawings write "ENGINE", "SENDING", "ICON ON A NOTICE".
        Text(title).textCase(.uppercase).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.tertiaryLabel)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, PhoneMetrics.gutter * 2).padding(.top, WhooshSpacing.s12)   // the shared caption: 12 above, 0 below (right on every other page; the Notifications gap is that page's own)
            .accessibilityAddTraits(.isHeader)
    }
}

/// A one-line note under a card.
struct SettingsPhoneNote: View {
    let text: String
    var body: some View {
        Text(text).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, PhoneMetrics.gutter * 2)
    }
}

/// The rounded card of a group: the grouped ground's own card colour, clipped so a pressed row keeps the corners.
struct SettingsPhoneCard<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        let shape = RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous)
        VStack(spacing: 0) { content }
            .background(PhoneGround.card, in: shape)
            .clipShape(shape)
            .padding(.horizontal, PhoneMetrics.gutter)
            .padding(.bottom, PhoneMetrics.groupGap)
    }
}

/// The hairline between two rows: it runs the card's full width (the labels part's `PhoneHair`, kit.css `.gr+.gr`).
struct SettingsPhoneDivider: View {
    var inset: CGFloat = 0
    // the hairline takes no height: a row pitch is the row itself (29 tile + 10 + 10 = 49 drawn), not 49 + the line
    var body: some View { Color.clear.frame(height: 0).overlay(alignment: .top) { PhoneHair(inset: inset) } }
}

/// One row of the home list: icon, name, a value, the chevron. The whole row is the target; its id is `iphone-settings.row.<word>`.
struct SettingsPhoneRow: View {
    let symbol: String
    let title: String
    let ax: String
    var value: String = ""
    var attention = false
    let action: () -> Void

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) {
            HStack(spacing: SettingsPhoneMetrics.paneIconGap) {
                PhonePaneIcon(symbol: symbol)
                Text(title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                // the drawn amber dot is 7 and stands close to the value (`.dotw`), not at the row's own gap
                HStack(spacing: WhooshSpacing.s6) {
                    if attention {
                        Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot).accessibilityHidden(true)
                    }
                    if !value.isEmpty {
                        PhoneGroupCount(words: value)
                    }
                }
                PhoneGroupChevron()
            }
            .phoneGroupRow().contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .accessibilityIdentifier(ax)
    }
}

/// One row of a choice list: the name, a check on the one picked.
struct SettingsPhoneChoice: View {
    let title: String
    let on: Bool
    let ax: String
    let action: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Button(action: { if PhoneLinePress.allowed() { action() } }) {
            HStack(spacing: WhooshSpacing.s12) {
                Text(title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                Image(systemName: "checkmark").font(.system(size: PhoneType.body.size, weight: .semibold)).foregroundStyle(WhooshPalette.accent)
                    .opacity(on ? 1 : 0)
            }
            .phoneGroupRow().contentShape(Rectangle())
        }
        .buttonStyle(SettingsRowPress())
        .animation(reduceMotion ? nil : .easeOut(duration: WhooshMotion.hoverTint), value: on)
        .accessibilityAddTraits(on ? .isSelected : [])
        .accessibilityIdentifier(ax)
    }
}

/// A page: the paper-grey grouped ground, the large title, the content, room at the foot for the frame's bar. The way out is the frame's key
/// (SettingsPhoneKeys: the foot bar on a phone, the side column on a closed Duo): a page draws no Back of its own. `onBack` stays in the call
/// for the AI hub page of SettingsAIPhone, which passes it; it is not drawn.
struct SettingsPhoneFrame<Content: View>: View {
    let title: String
    let titleAx: String
    var onBack: () -> Void = {}
    /// The screen's acts at the top line's right (Edit on Accounts).
    var acts: [PhoneTopAct] = []
    /// A back link naming the page the screen came from (the account page: "‹ Accounts"), drawn as the frame's own `PhoneTopBack`; none: the top line's parent link.
    var back: SettingsPhoneBack?
    /// The account page draws no large title: its card names the account (frame 54).
    var showsTitle = true
    @ViewBuilder var content: Content
    @Environment(\.phoneFrame) private var frame   // E2.10: the back row's drop on the Duo (PhoneHead.topKeyDrop)

    var body: some View {
        ZStack(alignment: .top) {
            PhoneGround.grouped.ignoresSafeArea()
            ScrollView {
                // The drawn `.top` (44) and `.ttl` (its title right under it, padding-top 2): no gap between them; the content follows at the page's own rhythm.
                VStack(alignment: .leading, spacing: 0) {
                    if let back {
                        HStack(spacing: 0) { PhoneTopBack(words: back.words, id: back.id, action: back.action); Spacer(minLength: 0) }
                            .padding(.leading, PhoneMetrics.topLead).padding(.trailing, PhoneMetrics.topTrail).frame(height: PhoneMetrics.topLine)
                            .offset(y: PhoneHead.topKeyDrop(frame))   // E2.10: on the Duo the back link's box from DUO_TOP_KEY_INK_PT, as PhoneTopLine's
                    } else {
                        PhoneTopLine(surface: SettingsPhoneKeys.surface, acts: acts)
                    }
                    if showsTitle {
                        Text(title).phoneText(PhoneType.largeTitle).foregroundStyle(WhooshPalette.label)
                            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s2)
                            .padding(.bottom, SettingsPhoneMetrics.titleBottom)
                            .accessibilityAddTraits(.isHeader).accessibilityIdentifier(titleAx)
                    }
                    VStack(alignment: .leading, spacing: 0) { content }
                        .coordinateSpace(name: SettingsPhoneSpace.column)
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { SettingsPhoneBoxes.shared.setPage(left: $0.minX, right: $0.maxX) }
                }
                .padding(.bottom, PhoneMetrics.listBottomRoom)
            }
            .scrollIndicators(.hidden)
            .phoneDuoTopBand(SettingsPhoneKeys.surface + ".page", ground: PhoneGround.grouped)   // E2.18: the Duo's top band while scrolled (PhoneDuoTopBand)
        }
        .onAppear { SettingsPhoneState.shared.appeared(AppModel.shared) }
        .phoneBarHidden()
    }
}

/// A back link with its own words (the page the screen came from).
struct SettingsPhoneBack {
    let words: String
    let id: String
    let action: () -> Void
    init(words: String, id: String, _ action: @escaping () -> Void) { self.words = words; self.id = id; self.action = action }
}

/// A group line's name over its second line, as the board draws a two-line row: the two lines' centres stand `twoLineCentres` apart (drawn 18, measured on the
/// pairs), and the pair stands `twoLineLift` below the row's centre. The row is `PHONE_TWO_LINE_ROW_PT` high (the ledger). No frame form of this exists in this
/// tree: Mailboxes, People and Labels each size their own.
struct SettingsPhoneTwoLine<Second: View>: View {
    let name: String
    @ViewBuilder var second: Second

    var body: some View {
        let nameLine = PhoneType.groupRow.lineHeight
        let secondLine = PhoneType.footnote.lineHeight
        VStack(alignment: .leading, spacing: SettingsPhoneMetrics.twoLineCentres - (nameLine + secondLine) / 2) {
            Text(name).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1)
                .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).midY } action: { y in SettingsPhoneBoxes.shared.setTwoLine(name: y, second: SettingsPhoneBoxes.shared.secondMid) }
            second
                .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).midY } action: { y in SettingsPhoneBoxes.shared.setTwoLine(name: SettingsPhoneBoxes.shared.nameMid, second: y) }
        }
        .padding(.top, SettingsPhoneMetrics.twoLineLift * 2)
    }
}

extension View {
    /// The row's height: the ledger's two-line row, never taller, never shorter.
    func settingsTwoLineRow() -> some View {
        frame(maxWidth: .infinity, minHeight: CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT), maxHeight: CGFloat(WhooshConstants.PHONE_TWO_LINE_ROW_PT), alignment: .leading)
    }
}

/// The one named space the account page's width measures share: the page column, 0 at its left edge.
enum SettingsPhoneSpace { static let column = "settingsPhoneColumn" }
