import SwiftUI

/// One pane's own foot, with two panes up (drawing iphone-duo-s1 O1; lead, 20 Nov: "the foot is per pane"): the frame then draws no foot across
/// the screen (PhoneFrame.framed), and each pane places this at its bottom (`safeAreaInset(edge: .bottom)`, so the pane's page ends above it).
/// A pane names its key set by its surface word, through the frame's one registry (PhoneFrameKeys.keys(for:)); nothing new on a key set.
/// - `.bar`: the plain phone's foot bar (way out, field, field key) on the pane's own OPAQUE ground (the list pane: O1's `listBar`);
/// - `.card`: the set's field alone, as O1's `dqr` card (the mail pane): a "From [emblem] address" line over the field's words, its sign and
///   microphone, on the accent's tint. A set with no field draws nothing.
struct PhoneFramePaneFoot: View {
    enum Form { case bar, card }
    let surface: String
    let form: Form
    /// The card's From line: the account the reply goes out from (the pane reads it from the open mail); nil draws no From line.
    var from: PhoneAccount?

    /// The bar's drop from the screen's bottom for the arrangement: the mail foot's own rule (PhoneMetrics.duoFootDrop(for:)).
    private var drop: CGFloat { PhoneMetrics.duoFootDrop(for: PhoneFrameState.shared.context) }

    var body: some View {
        // while the search owns the keys (O3), the other half's foot draws nothing: the mail runs down to the keyboard, no reply field
        if !(PhoneFrameKeys.searchOwnsKeys && surface != "iphone-search"), let keys = PhoneFrameKeys.keys(for: surface), let field = keys.field {
            switch form {
            case .bar:   // `.dpl .bar`: 12 from each side, 54 tall, 30 from the screen's bottom
                // the pane's OWN opaque ground from the bar's top to the screen's bottom (the O1 picture of 20:38, letter D: the ground stood on
                // the bar's footprint in the safe area, about 10 under the bar's top, and the list's last line showed around the key and the
                // field): laid under the bar itself, reaching the drop of 30 below it, then placed with it
                // ONE DROP across the fold (the lead, hinge-x21 of c3283f4c7: the list pane's bar 12 above the mail's foot): the arrangement's drop,
                // as the mail's own foot (PhoneOwnFoot), and the box shorter by what the drop is less, the bar unmoved inside it
                PhoneFootBar(keys: keys, pane: true)
                    .background(alignment: .top) {
                        PhoneFootGround(ground: PhoneFrameGrounds.ground(for: surface).color, serves: false).padding(.bottom, keys.findRaised ? 0 : -drop)
                    }
                    .phoneDrawnBottom(height: keys.findRaised ? Self.barHeight(keys) : PhoneMetrics.paneBarHeight - (PhoneMetrics.duoFootDrop - drop), raised: keys.findRaised, drop: drop)
                    .padding(.bottom, keys.findRaised ? PhoneMetrics.duoFieldRaisedBottom : 0)   // `.kbup .fld.dfld{bottom:8px}`: the raised field 8 above the keyboard
                    // UNIT E2: side by side the frame's band gives this foot (its tap reads the half, PhoneFootBand); the upright split's list part has
                    // no frame band under it and takes its own, by the band's one call. The foot names its surface for the frame's band while it draws
                    .overlay(alignment: .bottom) { if PhoneFrameState.shared.context.arrangement == PhoneArrangementRule.uprightSplit { PhoneFootBand(keys: keys, pane: true) } }
                    .onChange(of: surface, initial: true) { _, now in PhoneFootBand.listSurface = now }
                    .onDisappear { if PhoneFootBand.listSurface == surface { PhoneFootBand.listSurface = "" } }
            case .card:
                PhonePaneReplyCard(field: field, sign: keys.fieldSign, mic: keys.fieldAccessory, from: from)
            }
        }
    }
}

extension PhoneFramePaneFoot {
    /// The pane's bar height (the tester's walk, 23 Nov, the opened Duo's search: the offers' line over the raised field made the bar two
    /// rows, the 54 box centred them, the field sank under the keyboard and the line covered the list): at rest the drawn 54; raised, the
    /// raised field and, when offers stand, their line and its gap above it. The pane's inset is this height, so its list ends above both.
    /// WHAT STANDS OVER THE LIST'S LOWER END on a Duo with the keyboard up, as a VALUE from the frame's own metrics (never a measured frame; the
    /// lead, 23 Nov, for the search's edge): the raised bar (the field, and the offers' line with its gap when offers stand) and the 8 between it
    /// and the keyboard; 0 with the keyboard down (the bar's own box is then the safe area the list already ends at). Points above the keyboard's top.
    @MainActor static func cover(_ keys: PhoneKeySet?) -> CGFloat {
        guard let keys, keys.findRaised else { return 0 }
        return barHeight(keys) + PhoneMetrics.duoFieldRaisedBottom
    }

    @MainActor static func barHeight(_ keys: PhoneKeySet) -> CGFloat {
        guard keys.findRaised else { return PhoneMetrics.paneBarHeight }
        let offers = keys.find.map { !$0.offers.isEmpty } ?? false
        return PhoneMetrics.paneBarHeight + (offers ? PhoneMetrics.offerLine + PhoneMetrics.offerGap : 0)
    }
}

/// Drawing O1's reply card (duo.css `.dqr`: left 12, right 6, radius 18, the tint over the ground, a hairline ring and a soft shadow, padding
/// 10 12 9 14; `.qf` 13 in the second ink with a 6 gap; `.qt` 16 in the field's ink, 28 tall, 5 under the From line, its signs 8 apart).
/// The field's words are its button (the reply opens, the field's own id and act); the sign and the microphone keep theirs.
struct PhonePaneReplyCard: View {
    let field: PhoneKey
    let sign: PhoneKey?
    let mic: PhoneKey?
    let from: PhoneAccount?
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(alignment: .leading, spacing: PhoneMetrics.cardLineGap) {
            if let from {
                HStack(spacing: WhooshSpacing.s6) {
                    Text(Words.text("From")).phoneText(PhoneType.footnote)
                    PhoneAccountMark(account: from)
                    Text(from.address).phoneText(PhoneType.footnote).lineLimit(1).truncationMode(.middle)
                }
                .foregroundStyle(WhooshPalette.secondaryLabel)
            }
            HStack(spacing: WhooshSpacing.s8) {
                Button(action: field.action) {
                    Text(Words.text(field.word)).phoneText(PhoneType.callout).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                        .frame(maxWidth: .infinity, minHeight: PhoneMetrics.cardFieldHeight, alignment: .leading)
                        // unit K3.3: a 44 tall shape on the 28 drawn: 8 above and below, into the card's padding and the gap under its From line
                        .padding(.vertical, PhoneMetrics.paneFieldHitGrow).contentShape(Rectangle()).padding(.vertical, -PhoneMetrics.paneFieldHitGrow)
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text(field.word)).whooshAx(field.id)
                ForEach([sign, mic].compactMap { $0 }, id: \.id) { key in
                    Button(action: key.press) {
                        // the board's own sign when the key names one (the spark: PhoneSigns), else the system's symbol: `Image(systemName:)` of a
                        // drawn sign's name draws nothing (the O1 picture of 20:38: no spark beside the microphone)
                        Group {
                            if PhoneSigns.isDrawn(key.symbol) { PhoneDrawnSign(name: key.symbol, size: PhoneMetrics.fieldMic) }
                            else { Image(systemName: key.symbol).phoneSign(PhoneSign.fieldBox, fit: key.symbol).phoneSignBox(key.id) }
                        }
                        .foregroundStyle(WhooshPalette.label)
                            .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityLabel(Words.text(key.word)).whooshAx(key.id)
                }
            }
            .frame(height: PhoneMetrics.cardFieldHeight)
        }
        .padding(.top, PhoneMetrics.cardPadTop).padding(.bottom, PhoneMetrics.cardPadBottom)
        .padding(.leading, PhoneMetrics.cardPadLeading).padding(.trailing, PhoneMetrics.cardPadTrailing)
        .background {
            RoundedRectangle(cornerRadius: PhoneMetrics.paneCardRadius, style: .continuous).fill(WhooshPalette.mine)
                .background(RoundedRectangle(cornerRadius: PhoneMetrics.paneCardRadius, style: .continuous).fill(WhooshPalette.background))
                .overlay(RoundedRectangle(cornerRadius: PhoneMetrics.paneCardRadius, style: .continuous)
                    .stroke(WhooshPalette.separator, lineWidth: WhooshMetrics.separator / 2))
                .shadow(color: WhooshGlass.shadow.color(scheme), radius: WhooshSpacing.s8, y: WhooshSpacing.s6)
        }
        .phoneReplySource(field.id)   // the reply's card grows from this card (PhoneStackCover)
        .padding(.leading, PhoneMetrics.cardSideLeading).padding(.trailing, PhoneMetrics.cardSideTrailing).padding(.bottom, WhooshSpacing.s8)
        .accessibilityElement(children: .contain)
    }
}

/// The reply card's drawn sizes (duo.css `.dqr`, `.qf`, `.qt`), beside the frame's metrics.
extension PhoneMetrics {
    static let paneCardRadius: CGFloat = 18
    static let cardPadTop: CGFloat = 10
    static let cardPadTrailing: CGFloat = 12
    static let cardPadBottom: CGFloat = 9
    static let cardPadLeading: CGFloat = 14
    static let cardSideLeading: CGFloat = 12
    static let cardSideTrailing: CGFloat = 6
    static let cardLineGap: CGFloat = 5
    static let cardFieldHeight: CGFloat = 28
}

/// The opened Duo's list pane bar's own box (global points), for the state row only (`pane_foot_box`): the frame's `footBox` has ONE writer,
/// the stack's own foot (the lead, 22 Nov: on two panes the last of the two writers won).
@MainActor
enum PhonePaneFootBox {
    static var box: CGRect = .zero
}
