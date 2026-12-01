import SwiftUI

/// Screen 6's fold (ruling M2, lead 24 Nov, the owner's picture of 08:23: "Manual setup" cut by the foot bar): at rest, no word and no key of
/// the card is cut by the scroll's visible end. ONE way (lead, round 5): the visible end is the scroll view's own height (its container, which
/// does not depend on what it holds), handed down as a value; `WelcomeFoldStack` lays the parts out in flow from their own sizes and starts the
/// FIRST part that would cross that end under it, whole. No part's measured place feeds any padding, offset or frame (round 4's fold did: a
/// part's measure moved the part, the move changed the measure, and the closed Duo hung in the graph update, build 8d95521bb).
struct WelcomeFoldStack: Layout {
    /// the visible end in this stack's own coordinates; 0 or less: no fold (a field holds the keyboard, or the room is not known yet)
    var end: CGFloat
    var spacing: CGFloat = 0

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let rows = Self.rows(width: proposal.width, end: end, spacing: spacing, subviews)
        let width = proposal.width ?? rows.map(\.size.width).max() ?? 0
        return CGSize(width: width, height: rows.last.map { $0.y + $0.size.height } ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let rows = Self.rows(width: bounds.width, end: end, spacing: spacing, subviews)
        for (s, r) in zip(subviews, rows) {
            s.place(at: CGPoint(x: bounds.minX, y: bounds.minY + r.y), anchor: .topLeading, proposal: ProposedViewSize(width: bounds.width, height: nil))
        }
    }

    /// Each part at its own height (the width proposed, the height free), one under the other; the first whose foot would pass the end and
    /// whose top stands above it starts at the end. Pure: sizes in, places out, in the one layout pass.
    static func rows(width: CGFloat?, end: CGFloat, spacing: CGFloat, _ subviews: Subviews) -> [(y: CGFloat, size: CGSize)] {
        var y: CGFloat = 0, folded = false, out: [(y: CGFloat, size: CGSize)] = []
        for (i, s) in subviews.enumerated() {
            if i > 0 { y += spacing }
            let size = s.sizeThatFits(ProposedViewSize(width: width, height: nil))
            if !folded, end > 0, y < end - 0.5, y + size.height > end + 0.5 { y = end; folded = true }
            out.append((y, size))
            y += size.height
        }
        return out
    }
}

/// Where each part of the card stands, served for the check only (`fold_parts` on the add row): measured, never read by any view.
@MainActor @Observable
final class WelcomeAddFold {
    static let shared = WelcomeAddFold()

    /// a part's box in the window and the drawing of it that reported it (`token`): a part of the form leaving never erases the same name of
    /// the form coming in (round 5: the one-key form's `email` and `manual` were erased by the plain form's leaving parts)
    struct Place: Equatable, Sendable { var window: CGRect = .zero; var token = UUID() }
    private(set) var places: [String: Place] = [:]
    /// the scroll's visible end in the window (served)
    private(set) var visibleEnd: CGFloat = 0

    func report(_ name: String, _ p: Place) { if places[name] != p { places[name] = p } }

    func leave(_ name: String, token: UUID) { if places[name]?.token == token { places[name] = nil } }

    func room(end: CGFloat) { if visibleEnd != end { visibleEnd = end } }

    /// served on the add row: the visible end and each part's box in the window, top to bottom (the check reads that none crosses the end)
    var served: [ControlRow] {
        places.sorted { $0.value.window.minY < $1.value.window.minY }.map { k, v in
            ["name": k, "y": Double(v.window.minY), "h": Double(v.window.height)] as ControlRow
        }
    }
}

struct WelcomeAddFoldPart: ViewModifier {
    let name: String
    @State private var token = UUID()

    func body(content: Content) -> some View {
        content
            .onGeometryChange(for: WelcomeAddFold.Place.self, of: { [t = token] g in WelcomeAddFold.Place(window: g.frame(in: .global), token: t) }) { p in
                WelcomeAddFold.shared.report(name, p)
            }
            .onDisappear { WelcomeAddFold.shared.leave(name, token: token) }
    }
}

extension View {
    /// A part of screen 6's card, its box served for the check (ruling M2 reads that none crosses the visible end at rest).
    func welcomeFold(_ name: String) -> some View { modifier(WelcomeAddFoldPart(name: name)) }
}
