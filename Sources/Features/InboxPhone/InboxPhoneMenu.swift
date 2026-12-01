import SwiftUI

/// One item of an inbox menu (the long-press menu, the filter menu, the selection bar's More). `id` is the drawn control's ax id AND its
/// act's id on the socket (InboxPhoneFeature): the same word, the same call.
struct InboxMenuItem: Identifiable {
    let id: String
    let word: String
    let symbol: String
    var on = false
    /// kit `.cm .red` (brand.css): the word and the sign in the danger red (`--red`, the Mac's `danger` hue).
    var red = false
    /// kit `.cm .gap`: a band that sets this item and the ones after it apart from those before.
    var gapBefore = false
    let act: @MainActor () -> Void
}

/// The menu card (drawing `.cm`): an opaque card, one row per item, the word on the left and its sign on the right. Opaque on purpose:
/// nothing shows through a card (owner's rule). A press acts on the same frame.
struct InboxMenuCard: View {
    let items: [InboxMenuItem]
    /// The drawn width (InboxMenuWidth), nil: sized to its words.
    var width: CGFloat? = nil
    /// The card's own id, for the socket's measure.
    var ax: String? = nil
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { i, item in
                if item.gapBefore && i > 0 {
                    Rectangle().fill(PhoneGround.trackFill).frame(height: WhooshSpacing.s6)   // `.cm .gap`: the 7 px band of the 12 % fill
                }
                Button { item.act() } label: {
                    // kit.css `.cm div`: 16.5 px words (callout), a 20 px sign in the second ink (`.cm svg`, InboxDrawn), 11 x 16 padding, 44 tall at least.
                    HStack(spacing: WhooshSpacing.s12) {
                        // two lines, never cut (drawing 11: "Create a rule from this / message")
                        Text(item.word).phoneText(PhoneType.callout, emphasized: item.on).lineLimit(2).fixedSize(horizontal: false, vertical: true)
                            .foregroundStyle(item.red ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.label))
                        Spacer(minLength: WhooshSpacing.s8)
                        Image(systemName: item.on ? "checkmark" : item.symbol).font(.system(size: InboxDrawn.menuSignFont, weight: PhoneMetrics.groupSignWeight))
                            .frame(width: InboxDrawn.menuSign, height: InboxDrawn.menuSign)
                            .foregroundStyle(item.red ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.secondaryLabel))
                    }
                    .padding(.horizontal, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s10)
                    .frame(minHeight: PhoneMetrics.mailboxRow)
                    .contentShape(Rectangle())
                }
                .buttonStyle(PressStyle())
                .accessibilityAddTraits(item.on ? [.isButton, .isSelected] : .isButton)
                .whooshAx(item.id)
                if i < items.count - 1 && !items[i + 1].gapBefore {
                    Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2)
                }
            }
        }
        // kit.css `.cm`: a rounded card (16) on the card ground, its own lifted shadow, sized to its words (never a wide panel).
        .modifier(InboxMenuSize(width: width, ax: ax))
        .background(RoundedRectangle(cornerRadius: WhooshSpacing.s16, style: .continuous).fill(PhoneGround.card))
        .clipShape(RoundedRectangle(cornerRadius: WhooshSpacing.s16, style: .continuous))
        .shadow(color: WhooshGlass.Lift.shadow.color(scheme), radius: swiftUIShadowRadius(cssBlur: WhooshGlass.Lift.shadowBlur(scheme)), y: WhooshGlass.Lift.shadowY)
    }
}

/// Screen 11: a long press on a row dims the list and shows the mail's peek (subject, sender · time · tab, the opening lines) with its
/// menu under it. A tap on the dimmed list closes it. Every act of the row's swipes is a word here (risk RI-32).
struct InboxPhonePeek: View {
    let row: InboxRow
    /// The third field of the card: where the mail is (InboxPhoneProbe.peekPlace).
    let place: String
    let items: [InboxMenuItem]
    var close: () -> Void

    var body: some View {
        ZStack(alignment: .topLeading) {
            InboxPhoneVeil(id: "iphone-inbox.peek.close", close: close)
            // the drawn places (g1.mjs screen 11): the card at top 96, 14 from each side; the menu at top 312, 14 from the left (InboxDrawn)
            card.padding(.horizontal, InboxDrawn.peekSide).padding(.top, InboxDrawn.peekTop)
            InboxMenuCard(items: items, width: InboxMenuWidth.peek, ax: "iphone-inbox.peek.menu")
                .padding(.leading, InboxDrawn.peekSide).padding(.top, InboxDrawn.peekMenuTop)
        }
        .transition(.opacity)
    }

    private var card: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s6) {
            Text(row.subject).phoneText(InboxDrawn.peekTitle).foregroundStyle(WhooshPalette.label).lineLimit(2)   // `.peek h6`
            Text("\(row.senderName) · \(PhoneTime.words(row.receivedAtMs)) · \(place)").phoneText(PhoneType.footnote)
                .foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
            Text(row.preview).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.label)
                .lineLimit(InboxDrawn.peekLines).fixedSize(horizontal: false, vertical: true)
        }
        .padding(PhoneMetrics.gutter)
        .frame(maxWidth: .infinity, minHeight: InboxDrawn.peekCardHeight, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius, style: .continuous).fill(PhoneGround.card))
        .accessibilityElement(children: .combine)
        .whooshAx("iphone-inbox.peek.card")
    }
}

/// The menus' drawn widths (docs/design/boards/iphone-screens-s1 g1.mjs: screen 11 `cm(..., "width:262px")`, screen 13 `cm(..., "width:236px")`).
/// Rows for docs/CONSTANTS.md, named in docs/lanes/inbox.md (INBOX_MENU_PEEK_W 262, INBOX_MENU_FILTER_W 236).
enum InboxMenuWidth {
    static let peek: CGFloat = 262
    static let filter: CGFloat = 236
    /// The selection bar's More: drawn nowhere; the long-press menu's width, the same kind of card (screen 11).
    static let selectionMore: CGFloat = peek
}

/// A drawn width when there is one, else the card hugs its words; the card's id when it has one.
private struct InboxMenuSize: ViewModifier {
    let width: CGFloat?
    let ax: String?

    @ViewBuilder func body(content: Content) -> some View {
        if let width, let ax { content.frame(width: width).whooshAx(ax) }
        else if let width { content.frame(width: width) }
        else { content.fixedSize(horizontal: true, vertical: false) }
    }
}
