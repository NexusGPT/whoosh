import SwiftUI

/// One white card of screen 16 holding lines (drawing `.gl`): a hairline between two lines, never after the last.
struct MailboxesCard<Line: Identifiable, Content: View>: View {
    let lines: [Line]
    @ViewBuilder var content: (Line) -> Content

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(lines.enumerated()), id: \.element.id) { i, line in
                // kit.css `.gr+.gr{box-shadow:inset 0 1px 0 var(--line)}`: the line is INSET, it takes no height of its own: an overlay on the row, the card's full width
                content(line).overlay(alignment: .top) { if i > 0 { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) } }
            }
        }
        .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: PhoneMetrics.groupRadius, style: .continuous))
        .padding(.horizontal, PhoneMetrics.gutter).padding(.bottom, PhoneMetrics.groupGap)   // `.gl{margin:0 16px 14px}`
    }
}

/// A section's caption over its card (drawing `.sh`). A caption with an `act` is a button with a chevron: Labels opens the labels screen.
struct MailboxesCaption: View {
    let title: String
    var ax: String?
    var act: (() -> Void)?

    var body: some View {
        if let act, let ax {
            MailboxesPress(act: act) { line }.accessibilityAddTraits(.isHeader).whooshAx(ax)
        } else {
            line.accessibilityAddTraits(.isHeader)
        }
    }

    private var line: some View {
        HStack(spacing: WhooshSpacing.s4) {
            Text(title).textCase(.uppercase)
            if act != nil { PhoneGroupChevron() }
            Spacer(minLength: 0)
        }
        .phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
        .padding(.horizontal, MailboxesLook.captionSide).padding(.top, MailboxesLook.captionTop).padding(.bottom, MailboxesLook.captionBottom)
        .contentShape(Rectangle())
    }
}

/// One line of a card (drawing `.gr`): a neutral tile with its sign, the word, the count, a chevron. In Edit a mailbox that may be hidden
/// carries a tick instead of the chevron: ticked is shown, unticked is hidden. Unit S9.3: no closure held, so it compares on what it draws
/// (row, editing, hidden) and runs only when one of them changes.
struct MailboxesLine: View, Equatable {
    let row: MailboxesRow
    var editing = false
    var hidden = false

    var body: some View {
        let _ = PhoneBodies.ran(.mbrow)   // unit R2.2: this body's runs in the turn
        MailboxesPress(act: go) {
            HStack(spacing: PhoneMetrics.groupRowGap) {
                MailboxesTile(symbol: row.symbol).whooshAx(row.ax + ".tile")   // measurable parts of a line: the tile and the word (the pitch is read from the boxes)
                Text(row.title).phoneText(PhoneType.groupRow).foregroundStyle(WhooshPalette.label).lineLimit(1).whooshAx(row.ax + ".word")
                Spacer(minLength: WhooshSpacing.s4)
                if let n = row.count { PhoneGroupCount(words: "\(n)").contentTransition(.numericText()).whooshAx(row.ax + ".count") }
                trailing.whooshAx(row.ax + ".trail")
            }
            .whooshAx(row.ax + ".inner")        // the row's content before its padding: its height is the tallest part, read by IP-mailboxes-1.line-pitch
            .padding(.leading, PhoneMetrics.groupRowLead).padding(.trailing, PhoneMetrics.groupRowTrail).padding(.vertical, PhoneMetrics.groupRowPadV)
            .frame(minHeight: PhoneMetrics.groupRowMin)
            .contentShape(Rectangle())
        }
        .whooshAx(row.ax)
    }

    /// Unit S9.3: the act resolved here from the row, as its four builders gave it: a door opens its part, every other row is Mailboxes' tap.
    private func go() { if row.kind == .door { _ = PhoneRouter.shared.openPart("iphone-" + row.key) } else { _ = MailboxesPhoneState.shared.tap(row) } }

    @ViewBuilder private var trailing: some View {
        if editing && row.kind == .mailbox && MailboxesModel.hideable(row.key) {
            MailboxesTick(on: !hidden).accessibilityLabel(hidden ? "Not selected" : "Selected")
        } else {
            PhoneGroupChevron()
        }
    }
}
