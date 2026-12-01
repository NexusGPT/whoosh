import SwiftUI

/// What the open mail presents over itself above the frame's bar (moved out of ThreadPhoneScreen.swift, unchanged); its sheets are
/// ThreadSheetHost's (ThreadPhoneMore.swift), presented through the frame's sheet guard (`.phoneSheet`, ThreadPhoneScreen.swift).

/// A refused act, in words, above the bar: the mail stays and says why.
struct ThreadFailureLine: View {
    let words: String
    let dismiss: () -> Void

    var body: some View {
        HStack(spacing: WhooshSpacing.s8) {
            Circle().fill(WhooshPalette.warning).frame(width: PhoneMetrics.unreadDot, height: PhoneMetrics.unreadDot)
            Text(words).foregroundStyle(WhooshPalette.label).lineLimit(2)
            Spacer(minLength: 0)
            Button(Words.text("OK"), action: { PhoneTouchRecord.acted(); dismiss() }).buttonStyle(.plain).foregroundStyle(WhooshPalette.selection)
                .phoneText(PhoneType.subhead, emphasized: true).frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton)
                .accessibilityIdentifier("iphone-thread.failure.ok")
        }
        .phoneText(PhoneType.subhead)
        .padding(.leading, WhooshSpacing.s20).padding(.trailing, WhooshSpacing.s6)
        // kit.css's later `.undo{left:44px;right:44px}`: as wide as its place less 44 each side, never a typed width (root/frame 705afaf2d)
        .frame(maxWidth: .infinity).frame(minHeight: PhoneMetrics.roundButton)
        .whooshGlass(in: Capsule())
        .phoneUndoSides()
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.failure")
    }
}

/// A sheet of the open mail is as tall as its content (the lead's rule, 21 Nov: the Note sheet stood 230 points empty under Save, the Block
/// confirmation 200 under Cancel). The content is measured where it ends (no Spacer under it); until it is measured, the medium height.
struct ThreadSheetFit: ViewModifier {
    @State private var height: CGFloat = 0

    func body(content: Content) -> some View {
        content
            .padding(.bottom, WhooshSpacing.s16)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .presentationDetents(height > 0 ? [.height(height + WhooshSpacing.s16)] : [.medium])
    }
}

extension View {
    /// ThreadSheetFit: the sheet as tall as this content.
    func threadSheetFit() -> some View { modifier(ThreadSheetFit()) }
}
