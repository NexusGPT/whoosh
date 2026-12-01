import SwiftUI

/// The section line where the second group starts (the board's `.sec`): its words in small capitals over a hairline. The words come from the engine's
/// stage (`SearchPhoneModel.dividerTitle`): "Related", the ranking line, or "Other mails, by date".
struct SearchPhoneDivider: View {
    let title: String
    var body: some View {
        Text(title).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.tertiaryLabel).textCase(.uppercase).lineLimit(1)
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s12).padding(.bottom, WhooshSpacing.s6)
            .frame(maxWidth: .infinity, alignment: .leading)
            .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
            .accessibilityElement(children: .combine)
            .accessibilityAddTraits(.isHeader)
            .accessibilityIdentifier("iphone-search.divider")
    }
}

/// Screen 21: no mail holds the words and none is related. A large sign, "No match", the sentence that names the typed words, and, while one account
/// is picked, the button that takes the account off and searches every account.
struct SearchPhoneNoMatch: View {
    let model: SearchPhoneModel
    // The room the list gets (the scroll view's own height, which the foot's inset and the keyboard already shortened) is read by `containerRelativeFrame` closures in the
    // layout pass: no state, no measured frame fed back. The rule reads the room, never a device: when the drawn block does not fit, it keeps its order and its sizes
    // and its top gap shrinks, so the title and the key stand whole.
    private var stripTake: CGFloat { model.ownFoot }
    private var fullArea: CGFloat { SearchPhoneMetrics.noMatchArea - stripTake }
    private var keyAndLine: CGFloat { SearchPhoneMetrics.countBlock + SearchPhoneMetrics.saveKey + SearchPhoneMetrics.noMatchKeyGap }
    private var signHeight: CGFloat { SearchPhoneMetrics.noMatchDisc + WhooshSpacing.s8 + WhooshSpacing.s6 }
    /// A short room (a closed Duo with the keyboard up) takes the round glyph away first (its 72 and the 14 under it); the order of the rest and the sizes stay.
    /// The room is the scroll view's own height: the chips strip is the bar's, in the inset UNDER the list (the list ends at the chips' top), so it is not taken twice.
    private func dropsSign(_ room: CGFloat) -> Bool {
        room > 0 && room < keyAndLine + SearchPhoneMetrics.moreLine + SearchPhoneMetrics.noMatchBlock + WhooshSpacing.s8
    }
    private func blockHeight(_ room: CGFloat) -> CGFloat { SearchPhoneMetrics.noMatchBlock - (dropsSign(room) ? signHeight : 0) }
    private func area(_ room: CGFloat) -> CGFloat {
        guard room > 0 else { return fullArea }
        let pageRoom = room      // the visible page ends at the chips' top already (closed Duo, keyboard up: list y 0 to 208, chips y 208)
        // the key is never cut: when the closed line cannot stand under it too, the line is left to the scroll: the key ends 10 above the visible end, so the
        // closed line begins there and lies wholly below it, never across the chips
        let fixed = pageRoom >= keyAndLine + SearchPhoneMetrics.moreLine + blockHeight(room) + WhooshSpacing.s8 ? keyAndLine + SearchPhoneMetrics.moreLine : keyAndLine
        return min(fullArea, max(pageRoom - fixed, blockHeight(room) + WhooshSpacing.s8))
    }
    private func top(_ room: CGFloat) -> CGFloat {
        let a = area(room)
        guard a < fullArea else { return SearchPhoneMetrics.noMatchTop }
        return SearchPhoneMetrics.noMatchTop * max(0, a - blockHeight(room)) / (fullArea - blockHeight(room))
    }

    var body: some View {
        // frame 21: the empty block is laid from the top of the page at a fixed place (circle centre 318 on the 402 x 874 space; it does not move with the key),
        // the key stands right above the closed line, 22 from each side, 52 high on the grouped ground with the accent's words (kit.css `.btn.q`)
        VStack(spacing: 0) {
            // kit.css `.empty`: gap 6, `.big` margin-bottom 8, `b` 22 on a 1.2 line (26.4): the circle, 8 + 6, the title, 6, the text
            ZStack(alignment: .top) {
              Color.clear.containerRelativeFrame(.vertical, alignment: .top) { room, _ in area(room) }      // the block's least height, read from the room in the layout pass
              VStack(spacing: 0) {
                Color.clear.containerRelativeFrame(.vertical, alignment: .top) { room, _ in top(room) }      // the top gap, the same
                // the magnifier in the accent, on a disc of the accent's tint; in a short room its block is 0 high (clipped), by the container's own height
                Image(systemName: "magnifyingglass").font(.system(size: SearchPhoneMetrics.noMatchSign)).foregroundStyle(WhooshPalette.accent)
                    .frame(width: SearchPhoneMetrics.noMatchDisc, height: SearchPhoneMetrics.noMatchDisc)
                    .background(Circle().fill(WhooshPalette.accent.opacity(SearchPhoneMetrics.chipTint)))
                    .background { Color.clear.whooshAx("iphone-search.empty.circle") }      // the disc's own box (72), before the 14 under it
                    .padding(.bottom, WhooshSpacing.s8 + WhooshSpacing.s6).accessibilityHidden(true)
                    .containerRelativeFrame(.vertical, alignment: .top) { room, _ in dropsSign(room) ? 0 : signHeight }
                    .clipped()
                    .background { Color.clear.whooshAx("iphone-search.empty.sign") }      // 86 high with the glyph, 0 without it
                Text(Words.text("No match")).phoneText(PhoneType.emptyTitle).foregroundStyle(WhooshPalette.label)
                    .background { Color.clear.whooshAx("iphone-search.empty.title") }
                Text(SearchPhoneWords.noMatchLine(model)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).multilineTextAlignment(.center)
                    .padding(.top, WhooshSpacing.s6)
              }
              .padding(.horizontal, PhoneMetrics.gutter)
            }
            // the area is shortened by the chips line's height while the strip is open (`stripTake`), so the closed line ends above the chips
            .frame(maxWidth: .infinity, alignment: .top)
            Group {
                if model.filters.accountId != nil {
                    Button { _ = model.searchEveryAccount() } label: {
                        Text(Words.text("Search every account")).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.accent)
                            .frame(maxWidth: .infinity, minHeight: SearchPhoneMetrics.saveKey)
                            .background(RoundedRectangle(cornerRadius: SearchPhoneMetrics.saveKeyRadius, style: .continuous).fill(PhoneGround.trackFill)).contentShape(Rectangle())
                            .background { Color.clear.whooshAx("iphone-search.everywhere.box") }      // the box of the grey shape itself (358 wide), not of the padded row (402)
                    }
                    .buttonStyle(PressStyle()).padding(.horizontal, SearchPhoneMetrics.sheetSide)
                    .accessibilityIdentifier("iphone-search.everywhere")
                } else { Color.clear }
            }
            .frame(height: SearchPhoneMetrics.saveKey).padding(.bottom, SearchPhoneMetrics.noMatchKeyGap)
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-search.empty")
    }
}
