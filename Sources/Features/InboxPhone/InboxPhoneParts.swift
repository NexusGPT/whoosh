import SwiftUI

/// The empty and error states: a quiet glyph, one title, one line, one control at most.
struct PhoneEmpty: View {
    /// nil: no sign (drawing 8c draws none over "No account yet").
    let symbol: String?
    let title: String
    let line: String
    var key: (word: String, id: String, act: () -> Void)?
    /// The inbox's drawn form (kit.css `.empty .big`: the sign in the accent on a 72 tint disc; `.empty b` the heavier title).
    var badge = false
    /// The room from the block's top to the screen's foot: with it the block stands in the middle of that room less the foot's 120
    /// (kit.css `.empty{flex:1;place-content:center;padding:0 40px 120px}`); nil: under the tabs, as before (the other parts' pages).
    var room: CGFloat?

    var body: some View {
        VStack(spacing: WhooshSpacing.s6) {
            if let symbol, badge {
                Image(systemName: symbol).font(.system(size: InboxDrawn.emptySignFont, weight: .semibold)).foregroundStyle(WhooshPalette.accent)
                    .frame(width: InboxDrawn.emptyBadge, height: InboxDrawn.emptyBadge).background(Circle().fill(WhooshPalette.mine))
                    .padding(.bottom, WhooshSpacing.s8).accessibilityHidden(true)
            } else if let symbol {
                Image(systemName: symbol).font(.system(size: PhoneMetrics.roundButton)).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .padding(.bottom, WhooshSpacing.s8).accessibilityHidden(true)
            }
            Text(title).phoneText(badge ? PhoneType.emptyTitle : PhoneType.headline).foregroundStyle(WhooshPalette.label)   // `.empty b`
            Text(line).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).multilineTextAlignment(.center)
            if let key {
                Button(action: key.act) {
                    // The kit's button (drawing 8c `.fsb .p`, brand.css): a rounded rectangle 44 tall, radius 12, the filled control's blue (white on
                    // the selection blue, never on the accent: WhooshPalette.filledControl, lead ruling F1).
                    Text(key.word).phoneText(PhoneType.callout, emphasized: true).foregroundStyle(WhooshPalette.onAccent)
                        .padding(.horizontal, WhooshSpacing.s16).frame(minHeight: PhoneMetrics.roundButton)
                        .background(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius / 2, style: .continuous).fill(WhooshPalette.filledControl))
                }
                .buttonStyle(PressStyle()).padding(.top, WhooshSpacing.s12).whooshAx(key.id)
            }
        }
        .padding(.horizontal, WhooshSpacing.s32).padding(.top, room == nil ? PhoneMetrics.edgeFade / 2 : 0)
        .frame(maxWidth: .infinity, minHeight: room.map { max($0 - PhoneMetrics.listBottomRoom, 0) })
        .whooshAx("iphone-inbox.empty")
    }
}

/// Screen 14's notice (kit.css `.banner`): ONE small line in a rounded card on the quiet fill (`--chip`, WhooshPalette.fill), the amber dot first,
/// the words in the second ink. The stored list stays under it; nothing waits for the network.
struct InboxPhoneBanner: View {
    let lastSync: String?

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot).accessibilityHidden(true)
            Text(Self.words(lastSync)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1).truncationMode(.tail)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s8)
        .background(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius / 2, style: .continuous).fill(WhooshPalette.fill))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, WhooshSpacing.s6)
        .accessibilityElement(children: .combine)
        .whooshAx("iphone-inbox.banner")
    }

    /// "No network. Showing stored mail." then "Last sync 09:12." only when the engine reports a sync time.
    static func words(_ lastSync: String?) -> String {
        let head = Words.text("No network. Showing stored mail.")
        guard let lastSync else { return head }
        return head + " " + Words.text("Last sync %@", lastSync) + "."   // the catalogue's own key (the Mac's sync line), one name per thing
    }
}

/// Screen 13's chip under the tabs (kit.css `.fchip`): the filter's word in the accent, semibold, on the accent's tint (`--tint`, WhooshPalette.mine),
/// its × clears it.
struct InboxPhoneFilterChip: View {
    let word: String
    var clear: () -> Void

    var body: some View {
        Button(action: clear) {
            HStack(spacing: WhooshSpacing.s6) {
                Text(word).phoneText(PhoneType.footnote, emphasized: true)
                Image(systemName: "xmark").font(.system(size: WhooshTypography.caption.size, weight: .bold))
            }
            .foregroundStyle(WhooshPalette.accent)
            .padding(.leading, InboxDrawn.chipPadLeading).padding(.trailing, WhooshSpacing.s8).padding(.vertical, InboxDrawn.chipPadV)
            .background(Capsule().fill(WhooshPalette.mine))
            // laid at the pill's own height (`.fchip`); touched 44 tall, larger than the box (the frame's tab segment does the same)
            .contentShape(Rectangle().inset(by: -max(PhoneMetrics.roundButton - PhoneType.footnote.lineHeight - 2 * InboxDrawn.chipPadV, 0) / 2))
        }
        .buttonStyle(PressStyle())
        .accessibilityLabel(Words.text("Clear the filter %@", word))
        .whooshAx("iphone-inbox.filter.chip")
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, InboxDrawn.chipSide).padding(.bottom, InboxDrawn.chipBottom)   // kit.css `.fchip{margin:0 18px 6px}`
    }
}

/// Screen 12's bar: the acts over the ticked mail (Mark done, Snooze, Label, Unread, More), each disabled with nothing ticked.
struct InboxPhoneSelectBar: View {
    let state: InboxPhoneState
    let m: AppModel
    /// The pane the bar is drawn in: noted before each act, so the frame's undo capsule shows in that pane (PhonePanes, root/frame).
    @Environment(\.phonePane) private var pane

    var body: some View {
        let none = state.selected.isEmpty
        InboxSpaceAround(inset: InboxDrawn.selectBarInset) {   // kit.css `.sel5{justify-content:space-around;padding:0 8px}`
            key("iphone-inbox.selection.archive", SwipeAction.archive.title, SwipeAction.archive.symbol, none) { state.actOnSelection(.archive, in: m) }
            key("iphone-inbox.selection.snooze", SwipeAction.snooze.title, SwipeAction.snooze.symbol, none) { state.actOnSelection(.snooze, in: m) }
            key("iphone-inbox.selection.label", SwipeAction.label.title, SwipeAction.label.symbol, none) { state.actOnSelection(.label, in: m) }
            key("iphone-inbox.selection.read", Words.text(state.selectionMarksRead(m) ? "Read" : "Unread"), InboxDrawnSigns.read, none) {
                state.actOnSelection(.read, in: m)
            }
            key("iphone-inbox.selection.more", Words.text("More"), "ellipsis", none) { state.selectionMore.toggle() }
        }
        // kit.css `.sel5{left:10px;right:10px;height:60px;border-radius:30px}` (InboxDrawn): 60 tall, 10 from each side, a capsule
        .frame(maxWidth: .infinity).frame(height: InboxDrawn.selectBarHeight)
        .whooshGlass(in: Capsule()).padding(.horizontal, InboxDrawn.selectBarSide)
        .overlay(alignment: .bottomTrailing) {
            if state.selectionMore {
                // no board draws this card: it is the long-press menu's kind (the row's acts), so it takes that card's drawn width
                // (g1.mjs:10 screen 11 `cm(..., "width:262px")`), never the undo capsule's
                InboxMenuCard(items: InboxPhoneActs.selectionMore(in: m), width: InboxMenuWidth.selectionMore, ax: "iphone-inbox.selection.more.menu")
                    .padding(.trailing, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.barButton + WhooshSpacing.s8)
            }
        }
        .transition(.opacity)
    }

    /// One key of the bar (kit.css `.sel5 span`): the sign in the bar's ink, the word small in the second ink; the first key (Mark done) both in the
    /// accent (`.sel5 span:first-child`).
    private func key(_ id: String, _ word: String, _ symbol: String, _ off: Bool, _ act: @escaping () -> Void) -> some View {
        let first = id == "iphone-inbox.selection.archive"
        return Button { PhonePanes.shared.noteAct(pane); act() } label: {
            VStack(spacing: WhooshSpacing.s2) {
                Image(systemName: symbol).font(.system(size: PhoneType.headline.size))
                    .foregroundStyle(first ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.label))
                Text(word).whooshText(WhooshTypography.caption, emphasized: true).lineLimit(1)
                    .foregroundStyle(first ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.secondaryLabel))
            }
            .frame(minHeight: PhoneMetrics.barButton).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle()).disabled(PhoneTouchRecord.shut("inbox-key-off", off)).whooshAx(id)
    }
}
