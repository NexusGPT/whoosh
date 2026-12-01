import SwiftUI

/// UNIT LM1 S2a (the lead's design of 29 Nov 2026): the page's first card, "Apple Intelligence": one line saying in words whether it writes reply
/// drafts on this iPhone or why not (AppleReason's sentence, the phone's form); under it the sentence that the downloaded model below is for an
/// iPhone without Apple Intelligence or with it turned off. Every word in the first ink. The Mac draws nothing here.
struct SAIPhoneAppleCard: View {
    private static let P = "iphone-settings-ai.lm"

    var body: some View {
        #if os(iOS)
        let lm = PhoneLanguageModel.shared
        SettingsPhoneCard {
            SAILineBody(title: SAIPhoneModelWords.appleTitle) { SAITile(symbol: "sparkles") }.accessibilityElement(children: .combine).whooshAx(Self.P + ".apple")
            Text(lm.appleWords).phoneText(SAIType.note).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, PhoneMetrics.groupRowLead).padding(.bottom, PhoneMetrics.groupRowPadV)
                .whooshAx(Self.P + ".apple.words")
        }
        Text(SAIPhoneModelWords.modelFor).phoneText(SAIType.note).foregroundStyle(WhooshPalette.label).fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, SAIMetrics.capSide).padding(.bottom, SAIMetrics.noteBottom)
            .whooshAx(Self.P + ".model-for")
        #else
        EmptyView()
        #endif
    }
}
