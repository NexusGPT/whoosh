import SwiftUI

/// The chips under the title of screen 16 (drawing `.chips`): All, the first accounts with the Mac's emblem, then "+N" that opens screen 17.
/// The one on is the one the inbox will be read over. The emblem is the shared `AccountMark`; no colour is typed here.
struct MailboxesChips: View {
    let chips: [MailboxesChip]
    var pick: (String) -> Void

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: WhooshSpacing.s8) {
                ForEach(chips) { chip($0) }
            }
            .fixedSize(horizontal: false, vertical: true)
            .padding(.horizontal, PhoneMetrics.gutter)
        }
        .padding(.top, MailboxesLook.chipsTop).padding(.bottom, MailboxesLook.chipsBottom)
    }

    /// `.chips span`: the card fill with a hairline ring, a rounded corner of 17; `.on` is the ink fill with no ring.
    private func shell<V: View>(on: Bool, stretch: Bool = false, leading: CGFloat, @ViewBuilder _ content: () -> V) -> some View {
        content()
            .padding(.leading, leading).padding(.trailing, MailboxesLook.chipPadTrailing).padding(.vertical, MailboxesLook.chipPadVertical)
            .frame(maxHeight: stretch ? .infinity : nil)        // `.chips{display:flex}`: the row's items stretch to the tallest, so "All" is as tall as the account chips (the emblem's pill inside does not)
            .background(RoundedRectangle(cornerRadius: MailboxesLook.chipRadius, style: .continuous).fill(on ? AnyShapeStyle(WhooshPalette.label) : AnyShapeStyle(PhoneGround.card)))
            .overlay { if !on { RoundedRectangle(cornerRadius: MailboxesLook.chipRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WhooshMetrics.separator) } }
    }

    private func chip(_ c: MailboxesChip) -> some View {
        Button { pick(c.id) } label: {
            shell(on: c.on, stretch: true, leading: c.account != nil ? MailboxesLook.chipPadLeading : (c.id == "more" ? MailboxesLook.chipAddLeading : MailboxesLook.chipOnLeading)) {
                HStack(spacing: MailboxesLook.chipGap) {
                    if let a = c.account {
                        // the drawing's emblem sits in a pill of its own (`.chips span` matches the emblem's span too)
                        shell(on: false, leading: MailboxesLook.chipPadLeading) { PhoneAccountMark(account: a) }
                    }
                    Text(c.title).phoneText(MailboxesLook.chipText, emphasized: c.on).lineLimit(1)
                }
            }
            .foregroundStyle(c.id == "more" ? AnyShapeStyle(WhooshPalette.accent) : (c.on ? AnyShapeStyle(PhoneGround.list) : AnyShapeStyle(WhooshPalette.label)))
            .contentShape(RoundedRectangle(cornerRadius: MailboxesLook.chipRadius, style: .continuous))
        }
        .buttonStyle(PressStyle())
        .accessibilityAddTraits(c.on ? [.isButton, .isSelected] : .isButton)
        .whooshAx(c.ax)
    }
}
