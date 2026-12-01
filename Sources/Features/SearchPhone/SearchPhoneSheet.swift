import SwiftUI

/// Screen 22, "Save as smart folder": the list dims and a sheet rises over the keyboard with the folder's name and Save. The name is the smart
/// folder's; the core refuses an empty name, a mailbox's name and a name taken, and the refusal is said under the name in words, the sheet staying
/// open. The sheet is drawn in place over the screen, never as a presentation of its own (the phone has one navigation stack, the root's).
struct SearchPhoneSaveSheet: View {
    @Bindable var model: SearchPhoneModel
    @FocusState private var focused: Bool

    var body: some View {
        ZStack(alignment: .bottom) {
            // frame 22 (kit.css `.sheet`, `.grab`, `.inp`, `.btn`): a sheet across the page's width with its top corners round, the grabber, the title, the name in
            // a 50 pt field of the chip fill, and the Save key 52 pt high across it; Cancel stays (a card with a keyboard needs a way out), as a quiet word under the key
            VStack(alignment: .leading, spacing: 0) {
                Capsule().fill(WhooshPalette.separator).frame(width: SearchPhoneMetrics.grabberWidth, height: SearchPhoneMetrics.grabberHeight)
                    .frame(maxWidth: .infinity).padding(.top, WhooshSpacing.s8).padding(.bottom, WhooshSpacing.s10).accessibilityHidden(true)
                Text(Words.text("Save as smart folder")).phoneText(PhoneType.title3, emphasized: true).foregroundStyle(WhooshPalette.label)
                    .padding(.horizontal, SearchPhoneMetrics.sheetSide).padding(.bottom, WhooshSpacing.s10)
                    .accessibilityAddTraits(.isHeader)
                TextField(Words.text("Name the smart folder"), text: $model.name)
                    .focused($focused).phoneText(PhoneType.body).submitLabel(.done)
                    .onSubmit { _ = model.confirmName() }
                    .padding(.horizontal, SearchPhoneMetrics.fieldSide).frame(height: SearchPhoneMetrics.nameField)
                    .background(RoundedRectangle(cornerRadius: SearchPhoneMetrics.nameFieldRadius, style: .continuous).fill(PhoneGround.trackFill))
                    .padding(.horizontal, SearchPhoneMetrics.sheetSide).padding(.bottom, WhooshSpacing.s10)
                    .accessibilityIdentifier("iphone-search.save.field")
                if !model.fieldSays.isEmpty {
                    Text(model.fieldSays).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.warning).lineLimit(2)
                        .padding(.horizontal, SearchPhoneMetrics.sheetSide).padding(.bottom, WhooshSpacing.s6)
                        .accessibilityIdentifier("iphone-search.save.says")
                }
                Button { _ = model.confirmName() } label: {
                    Text(Words.text("Save")).phoneText(PhoneType.body, emphasized: true).foregroundStyle(WhooshPalette.onAccent)
                        .frame(maxWidth: .infinity, minHeight: SearchPhoneMetrics.saveKey)
                        .background(RoundedRectangle(cornerRadius: SearchPhoneMetrics.saveKeyRadius, style: .continuous).fill(WhooshPalette.selection)).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).padding(.horizontal, SearchPhoneMetrics.sheetSide).padding(.bottom, WhooshSpacing.s4)
                .accessibilityIdentifier("iphone-search.save.confirm")
                .background { Color.clear.whooshAx("iphone-search.save.confirm.box") }   // measured: Save stands on the screen above the keyboard
                Button { _ = model.cancelNaming() } label: {
                    Text(Words.text("Cancel")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.accent)
                        .frame(maxWidth: .infinity, minHeight: SearchPhoneMetrics.cancelKey).phoneHitLeast(.vertical, drawn: SearchPhoneMetrics.cancelKey)
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-search.save.cancel")
            }
            .frame(maxWidth: .infinity)
            .background(RoundedRectangle(cornerRadius: SearchPhoneMetrics.sheetRadius, style: .continuous).fill(WhooshPalette.panel))      // the sheet's own ground (`--sheetbg`)
            .padding(.horizontal, WhooshSpacing.s8).padding(.bottom, WhooshSpacing.s8)      // the container floats, round on four corners (lead's ruling for every sheet); its inside follows the drawing
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("iphone-search.save.sheet")
            .background { Color.clear.whooshAx("iphone-search.save.sheet.box") }
        }
        // the frame's one dim (PhoneFrameDim): the whole screen, the system's column included. It is a BACKGROUND, so it never makes this stack as tall as the
        // screen: the sheet still stands on the keyboard's own top (round c102811fb)
        .background { PhoneFrameDim(id: "iphone-search.save.dim") { _ = model.cancelNaming() } }
        .onAppear { focused = true }
    }
}
