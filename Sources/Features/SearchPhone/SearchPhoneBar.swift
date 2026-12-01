import SwiftUI

/// What floats above the frame's foot field, docked over the keyboard: the cards (the account picker of a command, a filter picker, the meaning model's
/// line), the Filter strip. The offers and the pills a tapped offer made are the frame's: its line above the field and its field. The field itself is the frame's typing foot (`SearchPhoneKeys.set`, `PhoneFootFind`),
/// which rides above the keyboard; so are Cancel and, with the keyboard down, Mailboxes and Compose. Glass only on these; the list under them is paper.
struct SearchPhoneBar: View {
    let model: SearchPhoneModel
    @Bindable var app: AppModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let _ = PhoneBodies.ran(.sbar)   // unit R2.2: this body's runs in the turn
        VStack(spacing: PhoneMetrics.barGap) {
            if model.moving { SearchPhoneMoveCard(model: model).transition(card) }
            if let m = model.menu { SearchPhoneMenuCard(model: model, menu: m).transition(card) }
            if model.filtersOpen { SearchPhoneChips(model: model).transition(card) }
        }
        .background { Color.clear.whooshAx("iphone-search.foot.box") }
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.menu)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.suggestions.map(\.id))
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.filtersOpen)
        .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.moving)
        // K2.2: the typed text reaches the search through the model's own watch (SearchTypedWatch), never through this view's update
    }

    /// A card rises UNDO_RISE_PX on the insert curve and fades: the inbox capsule's own move.
    private var card: AnyTransition {
        reduceMotion ? .opacity : .offset(y: WhooshMotion.undoRise).combined(with: .opacity)
    }
}

/// Account · Sender · Date · Attachments: four glass chips that scroll sideways, opened by the Filter control. A chip with a value shows it and a ×
/// that takes it off; the picker opens from the chip. Each target is 44 pt tall, the chip itself 32 pt (the inbox's segment).
struct SearchPhoneChips: View {
    let model: SearchPhoneModel

    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: PhoneMetrics.barGap) {
                ForEach(SearchPhoneRows.chips) { c in chip(c) }
            }
            .padding(.horizontal, PhoneMetrics.gutter)
        }
        .scrollIndicators(.hidden)
        .frame(height: PhoneMetrics.roundButton)
        .accessibilityIdentifier("iphone-search.filters")
        .background { Color.clear.whooshAx("iphone-search.filters.box") }
    }

    private func chip(_ c: SearchPhoneChip) -> some View {
        let on = c.value != nil
        let open = model.menu?.rawValue == c.kind
        return HStack(spacing: 0) {
            Button { toggle(c.kind) } label: {
                HStack(spacing: WhooshSpacing.s6) {
                    Text(SearchPhoneRows.chipLabel(c)).phoneText(PhoneType.subhead, emphasized: on).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    if !on && c.kind != "attachment" && c.kind != "domain" {
                        Image(systemName: "chevron.down").font(.system(size: PhoneType.footnote.size - 1, weight: .semibold))
                            .foregroundStyle(WhooshPalette.secondaryLabel)
                    }
                }
                .padding(.leading, PhoneMetrics.segmentPad).padding(.trailing, on ? WhooshSpacing.s4 : PhoneMetrics.segmentPad)
                .frame(height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-search.filter.\(c.kind)")
            .accessibilityAddTraits(on ? .isSelected : [])
            if on {
                Button { _ = model.clearFilter(c.kind) } label: {
                    Image(systemName: "xmark").font(.system(size: PhoneType.footnote.size, weight: .semibold)).foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(width: PhoneMetrics.roundButton - WhooshSpacing.s8, height: PhoneMetrics.roundButton).phoneHitLeast(.horizontal, drawn: PhoneMetrics.roundButton - WhooshSpacing.s8)
                }
                .buttonStyle(PressStyle()).accessibilityLabel(Words.text("Clear")).accessibilityIdentifier("iphone-search.filter.\(c.kind).clear")
            }
        }
        .frame(height: PhoneMetrics.roundButton)
        .background {
            ZStack {
                Capsule().fill(Color.clear).whooshGlass(in: Capsule())
                Capsule().fill(WhooshPalette.accent.opacity(on || open ? SearchPhoneMetrics.chipTint : 0))
            }
            .frame(height: PhoneMetrics.segmentHeight)
        }
        .animation(WhooshMotion.hover, value: on)
    }

    private func toggle(_ kind: String) {
        if kind == "attachment" { _ = model.toggleAttachment() } else if kind == "domain" { _ = model.clearFilter(kind) } else if let m = SearchPhoneMenu(rawValue: kind) { _ = model.toggleMenu(m) }
    }
}
