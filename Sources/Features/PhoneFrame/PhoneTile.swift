import SwiftUI

/// The row tile (`.tile`): the account mark at phone size. The same mark as the Mac's AccountMark (the account's
/// icon inside a ring in its colour, never a fill; dashed ring + orange dot = needs a sign-in), drawn as the
/// rounded square the glass-light board gives the 56 pt and 40 pt tiles. Accessibility: the account name.
struct PhoneTile: View {
    let account: PhoneAccount
    var small = false
    var unread = false

    private var side: CGFloat { small ? PhoneMetrics.tileSmall : PhoneMetrics.tile }
    private var radius: CGFloat { small ? PhoneMetrics.tileRadiusSmall : PhoneMetrics.tileRadius }
    private var stroke: CGFloat { small ? PhoneMetrics.tileStrokeSmall : PhoneMetrics.tileStroke }
    private var dash: [CGFloat] { account.needsAttention ? [CGFloat(WhooshConstants.ACCOUNT_RING_DASH_PX)] : [] }

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        ZStack {
            shape.fill(PhoneGround.list)
            shape.strokeBorder(AccountColour.ring(account.colour), style: StrokeStyle(lineWidth: stroke, dash: dash))
            Image(systemName: account.symbol)
                .font(.system(size: small ? PhoneMetrics.tileGlyphSmall : PhoneMetrics.tileGlyph, weight: .regular))
                .foregroundStyle(unread ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(WhooshPalette.secondaryLabel))
        }
        .frame(width: side, height: side)
        .overlay(alignment: .topTrailing) {
            if account.needsAttention {
                Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.tileBadge, height: PhoneMetrics.tileBadge)
                    .padding(WhooshSpacing.s2).background(Circle().fill(PhoneGround.list))
                    .offset(x: PhoneMetrics.tileBadge / 2 + WhooshSpacing.s2, y: -(PhoneMetrics.tileBadge / 2 + WhooshSpacing.s2))
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(account.markLabel)
        .accessibilityValue(account.needsAttention ? "\(account.address), needs a new sign-in" : account.address)
        .accessibilityIdentifier("account-mark")
    }
}

/// One mail row, as the accepted drawing draws it (docs/design/boards/iphone-screens-s1, k.mjs `row` and index.html `.row`, screen 9): the unread
/// dot at the far left (the tick while selecting), the account's emblem small and quiet (the Mac's chip, as the inbox's top draws it), then the
/// sender with the thread count and the time; the subject with the paperclip after it; one preview line cut with dots. No chevron, no pin sign:
/// the drawing draws neither (the row of the earlier layout mail-26 had a 56 pt tile and three preview lines). The row carries no buttons: its
/// acts live in the swipes and the long-press menu.
struct PhoneRow: View {
    let row: InboxRow
    let account: PhoneAccount
    var selecting = false
    var selected = false
    /// The opened Duo's list (duo-panes, drawing iphone-duo-s1 O1, duo.css `.row.cur`): the row whose mail the right pane shows, on the solid
    /// selection inset 6 from each side with a 12 corner, its words white, its quiet words at 84 %, no hairline under it. Never while selecting.
    var current = false
    /// The page's ground (PhoneStackDestination): on a grouped page a mail line stands in a card (the contact's mails, the swipes' sample), so
    /// it takes the card's ground, never the list's (the lead, dark pictures of c102811fb: black lines in (28, 28, 30) cards).
    @Environment(\.phonePageGround) private var pageGround

    var body: some View {
        let _ = PhoneBodies.ran(.row)   // unit R2.2: this body's runs in the turn
        HStack(alignment: .top, spacing: 0) {
            lead.frame(width: selecting ? PhoneMetrics.tick : WhooshMetrics.unreadDot).padding(.trailing, WhooshSpacing.s8)
            PhoneAccountMark(account: account)   // the list size, one place for every phone list (PhoneMarks.swift)
                .padding(.top, WhooshSpacing.s2).padding(.trailing, WhooshSpacing.s10)
            VStack(alignment: .leading, spacing: PhoneMetrics.rowLineGap) {
                HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s8) {
                    Text(row.senderName).phoneText(PhoneType.rowSender, emphasized: row.unread).foregroundStyle(ink(WhooshPalette.label)).lineLimit(1)
                    if row.threadCount > 1 {
                        Text("\(row.threadCount)").phoneText(PhoneType.footnote).foregroundStyle(quiet(WhooshPalette.secondaryLabel))
                    }
                    // the line's tags after the count (k.mjs `row`: `.tag` "Needs Reply", `.tag.d` "Draft"): its labels, as the Mac's line draws
                    // them (InboxRowView `row.labelNames`), then Draft while the thread holds a saved draft (RowFacts.hasDraft, as the Mac)
                    ForEach(row.labelNames, id: \.self) { PhoneRowTag(words: $0, draft: false, onSelection: on) }
                    if RowFacts.hasDraft(threadId: row.threadId, in: AppModel.shared) {
                        PhoneRowTag(words: Words.text("Draft"), draft: true, onSelection: on)
                    }
                    Spacer(minLength: WhooshSpacing.s6)
                    Text(PhoneTime.words(row.receivedAtMs)).phoneText(PhoneType.footnote).foregroundStyle(ink(WhooshPalette.secondaryLabel)).fixedSize()
                }
                HStack(spacing: PhoneMetrics.markGap) {
                    Text(row.subject).phoneText(PhoneType.rowSubject, emphasized: row.unread).foregroundStyle(ink(WhooshPalette.label)).lineLimit(1)
                    if row.attachmentCount > 0 {
                        // look S1 `.mk{margin-left:5px;color:var(--ink3)}`, `.mk svg{width:14px;height:14px}` under `.ph svg{stroke-width:1.7}`: the
                        // board's own thin clip in its 14 point box (pair 001: the system's paperclip filled the box, about 13 points, and light), in
                        // the drawing's third ink (`--ink3` #9a9aa6 light, #6e6e79 dark: the second ink at `markInk`, no colour typed here)
                        PhoneDrawnSign(name: PhoneSigns.clip, size: PhoneMetrics.markSign)
                            .foregroundStyle(quiet(WhooshPalette.secondaryLabel.opacity(PhoneMetrics.markInk)))
                    }
                }
                Text(row.preview).phoneText(PhoneType.rowPreview).foregroundStyle(quiet(WhooshPalette.secondaryLabel)).lineLimit(1).truncationMode(.tail)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.leading, WhooshSpacing.s10).padding(.trailing, PhoneMetrics.gutter)
        .padding(.top, PhoneMetrics.rowTop).padding(.bottom, PhoneMetrics.rowBottom + PhoneMetrics.rowBorder)
        // select mode (drawn frame 12, kit `.row.sel{background:var(--tint)}`, --tint = the Mac's `mine`, b.mjs): a selected line on the light accent ground
        .background { ZStack {
            pageGround == .grouped ? PhoneGround.card : PhoneGround.list
            if selecting && selected { Rectangle().fill(WhooshPalette.mine) }
            if on {
                RoundedRectangle(cornerRadius: PhoneMetrics.currentRowRadius, style: .continuous).fill(WhooshPalette.selection)
                    .padding(.horizontal, WhooshSpacing.s6)
            }
        } }
        // the hairline under the row runs across the whole line (drawing 9, `.row{border-bottom:1px solid var(--line)}` on the row's own box)
        .overlay(alignment: .bottom) {
            if !on { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
        .accessibilityValue(row.unread ? "unread" : "")
        // D5.4 (unit D5; the lead's film s158 F-b): THE LIT ROW CHANGES IN ONE FRAME. Its selection fill is a view put in or taken out (`if on`,
        // in the background above) while its words change only their colour (`ink`, `quiet`); when the open mail closes on the opened Duo the
        // change comes inside the panes' spring (DuoPanesView's list `.animation(..., value: shows)`), so the words' colour was carried by the
        // spring while the fill went at once: light words on the light ground for a frame or two. The change of `on` takes no animation, so the
        // fill and the words change together; the row's place still moves in the panes' spring.
        .transaction(value: on) { $0.animation = nil }
    }

    /// The current row's inks (duo.css `.row.cur .from,.r2,.time{color:#fff}` and `.r3,.tc,.mk{rgba(255,255,255,.84)}`); else the row's own.
    private var on: Bool { current && !selecting }
    private func ink(_ own: ThemeColor) -> AnyShapeStyle { on ? AnyShapeStyle(WhooshPalette.onAccent) : AnyShapeStyle(own) }
    private func quiet<S: ShapeStyle>(_ own: S) -> AnyShapeStyle {
        on ? AnyShapeStyle(WhooshPalette.onAccent.opacity(PhoneMetrics.currentQuiet)) : AnyShapeStyle(own)
    }

    /// The unread dot, or the tick while selecting (drawing screen 12 `.tick`).
    @ViewBuilder private var lead: some View {
        if selecting {
            Image(systemName: selected ? "checkmark.circle.fill" : "circle").font(.system(size: PhoneMetrics.tick))
                .foregroundStyle(selected ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.tertiaryLabel))
        } else if row.unread {
            Circle().fill(on ? WhooshPalette.onAccent : WhooshPalette.accent).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot)
                .padding(.top, WhooshSpacing.s8).accessibilityHidden(true)
        } else {
            Color.clear.frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot)
        }
    }
}

/// One tag on a mail line (look S1 index.html `.tag{font-size:11px;font-weight:600;color:var(--ink2);background:var(--chip);border-radius:6px;
/// padding:2px 6px}`, `.tag.d{color:var(--accent);background:var(--tint)}`; on the opened Duo's current row duo.css `.row.cur .tag{background:
/// rgba(255,255,255,.2);color:#fff}`): the caption at its emphasis, in the Mac's tokens (secondary ink on the key cap's grey; the accent on mine).
struct PhoneRowTag: View {
    let words: String
    let draft: Bool
    var onSelection = false

    var body: some View {
        Text(words).phoneText(PhoneType.rowTag, emphasized: true).lineLimit(1).fixedSize()
            .foregroundStyle(onSelection ? AnyShapeStyle(WhooshPalette.onAccent) : draft ? AnyShapeStyle(WhooshPalette.accent) : AnyShapeStyle(WhooshPalette.secondaryLabel))
            .padding(.horizontal, PhoneMetrics.tagPadH)
            // the drawn `padding:2px` above and below is the ground's, past the tag's own box: the line keeps the sender's height (lead, IN1:
            // the tagged line stood 2 taller than the others)
            .background {
                RoundedRectangle(cornerRadius: PhoneMetrics.tagRadius, style: .continuous)
                    .fill(onSelection ? AnyShapeStyle(WhooshPalette.onAccent.opacity(PhoneMetrics.tagOnSelection)) : draft ? AnyShapeStyle(WhooshPalette.mine) : AnyShapeStyle(WhooshPalette.keyCap))
                    .padding(.vertical, -PhoneMetrics.tagPadV)
            }
    }
}

/// The tag's drawn sizes (look S1 `.tag`; duo.css `.row.cur .tag` 20 %), beside the frame's metrics.
extension PhoneMetrics {
    static let tagPadV: CGFloat = 2
    static let tagPadH: CGFloat = 6
    static let tagRadius: CGFloat = 6
    static let tagOnSelection = 0.2
    static let markSign: CGFloat = 14             // look S1 `.mk svg{width:14px;height:14px}`
    static let markGap: CGFloat = 5               // `.mk{margin-left:5px}`
    /// The paperclip's ink: the second ink at this share over the row's ground gives the drawing's `--ink3` (light #6e6e73 at 0.7 over white
    /// is #9a9a9d against the drawn #9a9aa6; dark #a1a1a8 at 0.7 over black is #717176 against #6e6e79). The palette has no third ink this dark.
    static let markInk = 0.7
}

extension View {
    /// A phone type role: the ramp's font, tabular figures and the board's line height.
    func phoneText(_ style: TextStyleToken, emphasized: Bool = false) -> some View { whooshText(style, emphasized: emphasized) }
}
