import SwiftUI

/// THE ONE DIM under every overlay a screen draws itself (the lead, the closed Duo pictures of 9a7fc0349: a screen's own dim stopped at the
/// app's edge, the system's column plain white; kit.css `.dimmer`: the whole screen, the scrim over a blur of what is behind). A screen puts
/// `PhoneFrameDim(close:)` under its card, in place of its own scrim. It draws the face (one system material, the palette's sheet scrim) in
/// the screen's own box, and the frame draws the same face over the rest of the screen (the column on a closed Duo, the other half on an
/// opened one), above the column's keys: one dim, the whole screen. A tap on either part closes. Nothing runs at rest: no timer, no
/// animation of its own, the material only while a dim is up.
struct PhoneFrameDim: View {
    /// The screen's own id for its close control (e.g. `iphone-inbox.peek.close`), read out as "Close".
    let id: String
    let close: () -> Void
    @State private var owner = UUID()

    var body: some View {
        PhoneDimFace()
            .ignoresSafeArea(.all, edges: .all)
            .contentShape(Rectangle())
            .onTapGesture { PhoneTouchRecord.acted(); close() }
            .accessibilityAddTraits(.isButton).accessibilityLabel(Words.text("Close")).whooshAx(id)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { PhoneDimState.shared.show($0, owner, close) }
            .onDisappear { PhoneDimState.shared.hide(owner) }
    }
}

/// The dim's face: the palette's sheet scrim over the system's thinnest material through the kit (`whooshSystemMaterial`), as the inbox's
/// veil draws it (lane/inbox b1178f268), so a screen that moves to this layer looks the same.
struct PhoneDimFace: View {
    var body: some View {
        Rectangle().fill(WhooshPalette.sheetScrim).whooshSystemMaterial(.ultraThinMaterial, in: Rectangle())
    }
}

/// The dim a screen asked for: its own part's box and its close, and the frame part's laid box (served `dim_box`, `dim_hole`).
@MainActor @Observable
final class PhoneDimState {
    static let shared = PhoneDimState()
    private(set) var hole: CGRect = .zero
    private(set) var owner: UUID?
    @ObservationIgnored private(set) var close: (() -> Void)?
    @ObservationIgnored var laid: CGRect = .zero

    func show(_ box: CGRect, _ who: UUID, _ act: @escaping () -> Void) {
        if owner != who { owner = who }
        if hole != box { hole = box }
        close = act
    }
    func hide(_ who: UUID) {
        guard owner == who else { return }
        owner = nil; hole = .zero; close = nil; laid = .zero
    }

    /// The part of the screen's own dim that is SEEN: the frame masks the app away from the system's column, so there the frame draws.
    func seenHole(_ s: PhoneFrameState) -> CGRect {
        var seen = s.screen
        if s.context.columnEdge == .trailing, s.content.width > 0 { seen.size.width = s.content.maxX - seen.minX }
        if s.context.columnEdge == .leading, s.content.width > 0 { seen.size.width = seen.maxX - s.content.minX; seen.origin.x = s.content.minX }
        let part = hole.intersection(seen)
        return part.isNull ? .zero : part   // no part seen: no hole (never an infinite box served)
    }
}

/// The frame's part: the face over the whole screen less the screen's own seen part, placed in global points (origin 0), above the column.
struct PhoneFrameDimLayer: View {
    var body: some View {
        let d = PhoneDimState.shared
        if d.owner != nil {
            GeometryReader { g in
                let s = PhoneFrameState.shared
                let screen = s.screen
                let at = g.frame(in: .global).origin
                let hole = d.seenHole(s).offsetBy(dx: -screen.minX, dy: -screen.minY)
                let rest = Path { p in p.addRect(CGRect(origin: .zero, size: screen.size)); p.addRect(hole) }
                PhoneDimFace()
                    .mask { rest.fill(style: FillStyle(eoFill: true)) }
                    .contentShape(rest, eoFill: true)
                    .onTapGesture { PhoneTouchRecord.acted(); d.close?() }
                    .frame(width: screen.width, height: screen.height)
                    .position(x: screen.midX - at.x, y: screen.midY - at.y)
                    .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { d.laid = $0 }
            }
            .ignoresSafeArea(.all, edges: .all)
            .accessibilityHidden(true)
        }
    }
}
