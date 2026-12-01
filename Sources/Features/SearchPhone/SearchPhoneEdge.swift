import SwiftUI

/// The list's foot edge and the rule for what may not straddle it, decided IN THE LAYOUT PASS from sizes (the way the reply's foot does for its quoted card):
/// the layout is given the visible height by a probe child (`containerRelativeFrame`, the scroll view's own height, never a measured frame fed to a state) and
/// the foot's height (a constant while the chips strip is open). An element marked `searchRest()` that is not a plain row and would straddle the edge (it begins
/// above it and ends below it) is placed on the next screenful, at the edge, so at rest it stands whole below it and the person's scroll brings it in like any
/// content. It cannot ask for another pass: it reads no state, writes none, and its answer is a pure function of the children's sizes and two numbers.
struct SearchRestLayout: Layout {
    let foot: CGFloat

    private struct RestKey: LayoutValueKey { static let defaultValue = false }
    private struct ProbeKey: LayoutValueKey { static let defaultValue = false }

    static func markedRest(_ v: some View) -> some View { v.layoutValue(key: RestKey.self, value: true) }
    static func markedProbe(_ v: some View) -> some View { v.layoutValue(key: ProbeKey.self, value: true) }

    private func frames(_ width: CGFloat, _ subviews: Subviews) -> (frames: [CGRect], height: CGFloat) {
        let viewH = subviews.first { $0[ProbeKey.self] }.map { $0.sizeThatFits(ProposedViewSize(width: width, height: nil)).height } ?? 0
        let edge = viewH - foot
        var y: CGFloat = 0
        var out: [CGRect] = []
        for v in subviews {
            if v[ProbeKey.self] { out.append(CGRect(x: 0, y: 0, width: width, height: 0)); continue }       // the probe takes no room
            let size = v.sizeThatFits(ProposedViewSize(width: width, height: nil))
            if v[RestKey.self], viewH > 0, size.height > 0, y < edge, y + size.height > edge { y = edge }
            out.append(CGRect(x: 0, y: y, width: width, height: size.height))
            y += size.height
        }
        return (out, y)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        CGSize(width: proposal.width ?? 0, height: frames(proposal.width ?? 0, subviews).height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let f = frames(bounds.width, subviews).frames
        for (i, v) in subviews.enumerated() {
            v.place(at: CGPoint(x: bounds.minX + f[i].minX, y: bounds.minY + f[i].minY), anchor: .topLeading, proposal: ProposedViewSize(width: f[i].width, height: f[i].height))
        }
    }
}

extension View {
    /// An element that begins below the foot edge rather than straddle it at rest (SearchRestLayout).
    func searchRest() -> some View { SearchRestLayout.markedRest(self) }
}

/// The probe of the visible height: a clear view as tall as the scroll view (the layout reads it, nothing draws it).
func searchProbe() -> some View { SearchRestLayout.markedProbe(Color.clear.containerRelativeFrame(.vertical)) }
