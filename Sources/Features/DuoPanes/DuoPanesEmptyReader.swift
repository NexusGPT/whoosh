import SwiftUI

/// The reader's empty state on the stack's half of the opened Duo (the lead's ruling, 23 Nov): with no row in the list and nothing open, the
/// right half shows what the Mac's reader shows with no mail, its catalogue title "No conversation open" (ReaderEmpty's first line; its second
/// names a Mac key, Enter, and is not said on a touch screen), in the phone's look of an empty state's title (PhoneType.emptyTitle, kit.css
/// `.empty b{font:700 22px/1.2}`), full strength, on the panes' ground. Drawn in the side pane's overlay, which spans both halves: it stands
/// past the list's half and the fold's gap (the stack's box), over the stack's second list and its foot, edge to edge in height, and takes the touches
/// there. Nothing is drawn when the list holds a row.
/// UPRIGHT (the lead's R3, 24 Nov; the owner's picture "half open": the tabs and "No account yet" drawn twice, one above the other): the same
/// reader over the mail half, from the layer's top to the stack's bottom (the upright split's side pane overlay, DuoUprightSide.pane), while
/// DuoUprightSide.readerEmpty says so. Each one drawn is counted while it stands (DuoPanesState.emptyReaders, served in `iphone-duo.drawn`).
struct DuoPanesEmptyReader: View {
    /// The upright split's mail half (the stack above the list half), else the two panes' right half.
    var upright = false
    private let m = AppModel.shared
    /// This reader's own token in the drawn set (DuoPanesState.emptyReaders).
    @State private var token = UUID()

    var body: some View {
        if upright ? DuoUprightSide.readerEmpty(m) : DuoPanesActs.rightIsEmpty(m) {
            // the stack's half, read where this layer stands: the root's stack box (global) against this layer's own box
            GeometryReader { g in
                if upright { reader.padding(.bottom, trail(g)) } else { reader.padding(.leading, lead(g)) }
            }
        }
    }

    /// The stack's half starts past the list's half and the fold's gap: its box on the screen (PhoneFrameState.stackBox) less this layer's own
    /// left edge, in this layer's points (the frame's scale).
    private func lead(_ g: GeometryProxy) -> CGFloat {
        let s = PhoneFrameState.shared
        return max(0, (s.stackBox.minX - g.frame(in: .global).minX) / (s.scale > 0 ? s.scale : 1))
    }

    /// Upright: the stack's half ends where the fold's band (or the list half) begins: this layer's bottom less the stack box's bottom, in this
    /// layer's points (the frame's scale).
    private func trail(_ g: GeometryProxy) -> CGFloat {
        let s = PhoneFrameState.shared
        return max(0, (g.frame(in: .global).maxY - s.stackBox.maxY) / (s.scale > 0 ? s.scale : 1))
    }

    private var reader: some View {
            ZStack {
                DuoPanesMotion.ground.ignoresSafeArea(.container, edges: upright ? [.top] : [.top, .bottom])
                Text(Words.text("No conversation open")).phoneText(PhoneType.emptyTitle).foregroundStyle(WhooshPalette.label)
                    .multilineTextAlignment(.center).padding(.horizontal, WhooshSpacing.s32)
            }
            .contentShape(Rectangle())
            .accessibilityElement(children: .combine)
            .whooshAx("iphone-duo.reader.empty")
            .onAppear { _ = DuoPanesState.shared.emptyReaders.insert(token) }
            .onDisappear { _ = DuoPanesState.shared.emptyReaders.remove(token) }
    }
}
