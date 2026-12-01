import SwiftUI

/// A reply carries the message it answers, folded; a tap shows it.
struct ComposerPhoneQuote: View {
    let state: ComposerPhoneState
    @Bindable var model: ComposerModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        if !model.quoted.isEmpty {
            VStack(alignment: .leading, spacing: WhooshSpacing.s6) {
                Button { PhoneTouchRecord.acted(); withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { state.quotedOpen.toggle() } } label: {
                    HStack(spacing: WhooshSpacing.s6) {
                        Image(systemName: "ellipsis").font(.system(size: PhoneType.footnote.size, weight: .semibold))
                        Text(state.quotedOpen ? "Hide quoted text" : "Show quoted text").phoneText(PhoneType.subhead)
                    }
                    .foregroundStyle(WhooshPalette.secondaryLabel).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.quotedToggle)
                if state.quotedOpen {
                    ForEach(model.quoted) { q in
                        VStack(alignment: .leading, spacing: 0) {
                            Text("\(q.from) · \(q.time)").phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.sidebarSecondaryLabel)
                            Text(q.text).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(8)
                        }
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter)
            .accessibilityIdentifier(ComposerPhoneIds.quoted)
        }
    }
}
