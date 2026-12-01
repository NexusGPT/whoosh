import SwiftUI

/// The closed line under the related mail (the board's `.closed`): "All other mail" and its count with a chevron. A tap opens the rest under it, the
/// same tap closes it. A 44 pt target.
struct SearchPhoneMoreLine: View {
    let model: SearchPhoneModel
    /// frame 21: the closed line stands alone between two hairlines, 47 high
    var framed = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Button { guard PhoneLinePress.allowed() else { return }; model.toggleRest() } label: {
            HStack(spacing: WhooshSpacing.s6) {
                Text(SearchResultsList.moreTitle).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label).lineLimit(1)
                Spacer(minLength: WhooshSpacing.s8)
                Text(IndexProgress.number(model.restCount)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
                Image(systemName: "chevron.right").font(.system(size: PhoneType.footnote.size, weight: .semibold)).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .rotationEffect(.degrees(model.restOpen ? 90 : 0))
                    .animation(reduceMotion ? nil : WhooshMotion.newRow, value: model.restOpen)
            }
            .padding(.horizontal, PhoneMetrics.gutter).frame(minHeight: framed ? SearchPhoneMetrics.moreLine : PhoneMetrics.roundButton).contentShape(Rectangle())
            .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) }
            .overlay(alignment: .bottom) { if framed { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator / 2) } }
        }
        .buttonStyle(SearchRowPressStyle())
        .accessibilityLabel(model.restOpen ? Words.text("Hide all other mail") : Words.text("Show all other mail"))
        .accessibilityIdentifier("iphone-search.more")
        .background { Color.clear.whooshAx("iphone-search.more.box") }
    }
}

/// "Search by meaning: 1,240 of 3,000 mails ready": the quiet line under the closed one while the meaning index is still being made (screen 20). The
/// figures are the index's own (`IndexProgressModel`, the Settings card's source); once the index is whole the line is gone.
@MainActor
enum SearchPhoneIndex {
    static var line: String? {
        let s = IndexProgressModel.shared.status
        guard IndexProgress.isBuilding(s) else { return nil }
        return Words.text("Search by meaning: %@ of %@ mails ready", IndexProgress.number(s.indexed), IndexProgress.number(IndexProgress.total(s)))
    }
}

struct SearchPhoneIndexLine: View {
    var body: some View {
        if let line = SearchPhoneIndex.line {
            HStack(spacing: WhooshSpacing.s6) {
                Image(systemName: "sparkles").font(.system(size: PhoneType.footnote.size)).foregroundStyle(WhooshPalette.tertiaryLabel)
                Text(line).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
            }
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s12)
            .accessibilityElement(children: .combine)
            .accessibilityIdentifier("iphone-search.index")
        }
    }
}
