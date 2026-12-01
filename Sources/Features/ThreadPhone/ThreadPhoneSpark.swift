import SwiftUI

/// A sheet row's sign: a system symbol, or a sign the board draws itself (the outlined sparkle), which lives ONCE in the frame
/// (PhoneSigns and PhoneDrawnSign, Sources/Features/PhoneFrame/PhoneDrawnSign.swift, root/frame 216e1f3e5).
struct ThreadRowGlyph: View {
    let symbol: String
    let size: CGFloat

    var body: some View {
        if PhoneSigns.isDrawn(symbol) {
            PhoneDrawnSign(name: symbol, size: size)
        } else {
            // the frame's one sign weight (PhoneMetrics.groupSignWeight, .medium, PhoneGroupMetrics.swift on root/frame): the drawings' signs
            Image(systemName: symbol).font(.system(size: size * 0.8, weight: PhoneMetrics.groupSignWeight))
        }
    }
}
