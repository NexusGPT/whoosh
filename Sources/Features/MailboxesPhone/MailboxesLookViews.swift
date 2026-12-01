import SwiftUI

/// The views of screens 16 and 17 that carry the look (MailboxesLook holds only the values, no view: a type size is named once, in a file without views).
/// The tick of a line (drawing `.tick`): a thin ring in the third ink, or the accent disc with a check when on.
struct MailboxesTick: View {
    let on: Bool

    var body: some View {
        ZStack {
            if on {
                Circle().fill(WhooshPalette.accent)
                Image(systemName: "checkmark").font(.system(size: MailboxesLook.tickGlyph, weight: .heavy)).foregroundStyle(WhooshPalette.onAccent)
            } else {
                Circle().strokeBorder(WhooshPalette.tertiaryLabel, lineWidth: MailboxesLook.tickRing)
            }
        }
        .frame(width: MailboxesLook.tick, height: MailboxesLook.tick)
    }
}

/// The icon tile of a line (drawing `.gi`): the frame's tile and sign (PhoneGroupSign), the Mac's symbol.
struct MailboxesTile: View {
    let symbol: String

    var body: some View {
        RoundedRectangle(cornerRadius: PhoneMetrics.groupTileRadius, style: .continuous).fill(PhoneGround.trackFill)
            .frame(width: PhoneMetrics.groupTile, height: PhoneMetrics.groupTile)
            .overlay { PhoneGroupSign(symbol: symbol) }
    }
}

/// A line's press that a drag does not trigger. A finger that travelled more than `MailboxesLook.pressTravel` points before it lifts is not a press (the system's own rule
/// for a list row; Apple Mail does nothing on a sideways drag along a line, the owner's back swipe must not open a mailbox on the first page). A plain tap runs at
/// once: the guard only reads the finger's travel, it adds no wait. The press look is the plain button's.
struct MailboxesPress<Label: View>: View {
    var act: () -> Void
    @ViewBuilder var label: () -> Label
    @State private var travelled = false

    var body: some View {
        Button {
            if travelled { return }
            PhoneTouchRecord.acted(); act()
        } label: { label() }
        .buttonStyle(.plain)
        .simultaneousGesture(DragGesture(minimumDistance: 0)
            .onChanged { v in
                if hypot(v.translation.width, v.translation.height) > MailboxesLook.pressTravel { travelled = true }
            }
            .onEnded { _ in DispatchQueue.main.async { travelled = false } })   // after the button's own action of the same lift
    }
}

